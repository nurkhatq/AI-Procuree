"""
unsupervised_analysis.py

Короткое описание:
- Подключается к SQLite `goszakup_fraud_db.sqlite` (по умолчанию в рабочей папке).
- Собирает фичи по лотам (amount, время публикации, число заявок, число уникальных поставщиков, наличие в ЧС и т.д.).
- Обрабатывает признаки (логарифм суммы, масштабирование).
- Выполняет: PCA, KMeans (с выбором K), DBSCAN, IsolationForest, LocalOutlierFactor.
- Строит граф со-участия поставщиков (supplier-supplier) по общим `buy_id`.
- Сохраняет: `clusters.csv`, `anomalies.csv`, `graph_nodes.csv`, `graph_edges.csv` и при желании новые таблицы в БД.

Запуск (пример):
python3 unsupervised_analysis.py --db goszakup_fraud_db.sqlite --sample 2000 --output_dir outputs --no_plots

Зависимости: pandas, numpy, scikit-learn, networkx, matplotlib (опционально)
"""

import argparse
import sqlite3
import os
import sys
import time

try:
    import pandas as pd
    import numpy as np
    from sklearn.preprocessing import StandardScaler
    from sklearn.decomposition import PCA
    from sklearn.cluster import KMeans, DBSCAN
    from sklearn.ensemble import IsolationForest
    from sklearn.neighbors import LocalOutlierFactor
except Exception as e:
    print("Ошибка импорта библиотек. Установите pandas, numpy, scikit-learn. Подробности:", e)
    sys.exit(1)

# networkx optional
try:
    import networkx as nx
    from networkx.algorithms import community
except Exception:
    nx = None


def get_lot_features(conn, limit=None):
    """Извлекаем основные признаки для лотов."""
    cur = conn.cursor()
    limit_clause = f"LIMIT {int(limit)}" if limit else ""

    # Соберём основные поля + агрегаты по заявкам и контрактам
    query = f"""
    SELECT
        l.id as lot_id,
        l.trd_buy_id as buy_id,
        l.amount as amount,
        l.index_date as index_date,
        CAST(strftime('%H', l.index_date) AS INTEGER) as hour,
        CAST(strftime('%w', l.index_date) AS INTEGER) as weekday,
        (SELECT COUNT(1) FROM applications a WHERE a.buy_id = l.trd_buy_id) as applications_count,
        (SELECT COUNT(DISTINCT a.supplier_id) FROM applications a WHERE a.buy_id = l.trd_buy_id) as unique_suppliers,
        (SELECT COUNT(DISTINCT c.supplier_id) FROM contracts c WHERE c.trd_buy_id = l.trd_buy_id) as contract_suppliers_count,
        CASE WHEN EXISTS(
            SELECT 1 FROM blacklist b
            JOIN suppliers s ON b.supplier_biin = s.bin
            JOIN applications a2 ON a2.supplier_id = s.pid
            WHERE a2.buy_id = l.trd_buy_id
        ) THEN 1 ELSE 0 END as blacklist_involved
    FROM lots l
    {limit_clause}
    """

    df = pd.read_sql_query(query, conn)
    return df


def prepare_features(df):
    df2 = df.copy()
    # Заполняем NA
    df2['applications_count'] = df2['applications_count'].fillna(0)
    df2['unique_suppliers'] = df2['unique_suppliers'].fillna(0)
    df2['contract_suppliers_count'] = df2['contract_suppliers_count'].fillna(0)
    df2['blacklist_involved'] = df2['blacklist_involved'].fillna(0)
    df2['hour'] = df2['hour'].fillna(0)
    df2['weekday'] = df2['weekday'].fillna(0)

    # Логарифм суммы (смещение)
    df2['log_amount'] = np.log1p(df2['amount'].astype(float).fillna(0))

    features = df2[['log_amount', 'applications_count', 'unique_suppliers', 'contract_suppliers_count', 'blacklist_involved', 'hour', 'weekday']].astype(float)

    scaler = StandardScaler()
    X = scaler.fit_transform(features)

    return X, df2, scaler


def run_pca(X, n_components=2):
    pca = PCA(n_components=n_components, random_state=42)
    Xp = pca.fit_transform(X)
    return pca, Xp


def run_kmeans(X, ks=(4,6,8)):
    results = {}
    for k in ks:
        km = KMeans(n_clusters=k, random_state=42, n_init=10)
        labels = km.fit_predict(X)
        results[k] = (km, labels)
    return results


def run_dbscan(X, eps=0.5, min_samples=5):
    db = DBSCAN(eps=eps, min_samples=min_samples)
    labels = db.fit_predict(X)
    return db, labels


def run_anomaly_detectors(X, contamination=0.01):
    iso = IsolationForest(contamination=contamination, random_state=42)
    iso_scores = iso.fit_predict(X)

    lof = LocalOutlierFactor(n_neighbors=20, contamination=contamination)
    lof_scores = lof.fit_predict(X)

    return iso, iso_scores, lof, lof_scores


def build_supplier_graph(conn, limit_buy_ids=None, min_cooccur=1):
    if nx is None:
        print("networkx не установлен — графовая аналитика пропущена.")
        return None, None

    cur = conn.cursor()
    # получим пары supplier_id по buy_id
    limit_clause = ''
    if limit_buy_ids:
        # если limit передан как число — возьмём первые N процедур
        limit_clause = f"LIMIT {int(limit_buy_ids)}"

    q_buy_ids = f"SELECT DISTINCT buy_id FROM applications {limit_clause}"
    buy_ids = [r[0] for r in cur.execute(q_buy_ids).fetchall()]

    # соберём map: buy_id -> list(suppliers)
    buy_suppliers = {}
    for buy in buy_ids:
        rows = cur.execute("SELECT supplier_id FROM applications WHERE buy_id = ?", (buy,)).fetchall()
        sids = [r[0] for r in rows if r[0] is not None]
        if len(sids) > 0:
            buy_suppliers[buy] = sids

    # постороим граф со-участия
    G = nx.Graph()
    for buy, sids in buy_suppliers.items():
        # добавляем узлы
        for s in sids:
            G.add_node(s)
        # добавляем рёбра между каждой парой
        for i in range(len(sids)):
            for j in range(i+1, len(sids)):
                a, b = sids[i], sids[j]
                if G.has_edge(a,b):
                    G[a][b]['weight'] += 1
                    G[a][b]['buys'].append(buy)
                else:
                    G.add_edge(a,b, weight=1, buys=[buy])

    # уберём рёбра с малым весом
    edges_to_remove = [(u,v) for u,v,d in G.edges(data=True) if d.get('weight',0) < min_cooccur]
    G.remove_edges_from(edges_to_remove)

    # метрики
    degree = dict(G.degree())
    pagerank = nx.pagerank(G) if G.number_of_nodes() > 0 else {}

    # сообщества (greedy modularity)
    try:
        communities = list(community.greedy_modularity_communities(G))
    except Exception:
        communities = []

    return G, {'degree': degree, 'pagerank': pagerank, 'communities': communities}


def save_results(output_dir, df_meta, kmeans_results, dbscan_labels, iso_scores, lof_scores, G_info, conn=None, write_db=False):
    os.makedirs(output_dir, exist_ok=True)

    # базовый df с метаданными
    df_out = df_meta[['lot_id','buy_id','amount','index_date']].copy()

    # KMeans: возьмём один набoр (например k=6 если есть)
    if len(kmeans_results) > 0:
        k = sorted(kmeans_results.keys())[0]
        df_out[f'kmeans_{k}'] = kmeans_results[k][1]
        # можно добавить все k'ы как колонки
        for kk,(model, labels) in kmeans_results.items():
            df_out[f'kmeans_{kk}'] = labels

    df_out['dbscan_label'] = dbscan_labels
    df_out['isolation_score'] = iso_scores
    df_out['lof_score'] = lof_scores

    csv_path = os.path.join(output_dir, 'clusters_and_anomalies.csv')
    df_out.to_csv(csv_path, index=False)
    print('Saved', csv_path)

    # Сохраняем граф
    if G_info and nx is not None:
        G, metrics = G_info
        nodes = []
        for n in G.nodes():
            nodes.append({'supplier_id': n, 'degree': G.degree(n), 'pagerank': metrics['pagerank'].get(n, 0)})
        edges = []
        for u,v,d in G.edges(data=True):
            edges.append({'supplier1':u, 'supplier2':v, 'weight': d.get('weight',1), 'buys': '|'.join(map(str,d.get('buys',[])))})

        pd.DataFrame(nodes).to_csv(os.path.join(output_dir, 'graph_nodes.csv'), index=False)
        pd.DataFrame(edges).to_csv(os.path.join(output_dir, 'graph_edges.csv'), index=False)
        print('Saved graph nodes/edges to', output_dir)

    # Опционально — записать таблицы в БД
    if write_db and conn is not None:
        df_out.to_sql('analysis_clusters', conn, if_exists='replace', index=False)
        if G_info and nx is not None:
            nodes_df = pd.DataFrame([{'supplier_id': n, 'degree': G_info[0].degree(n), 'pagerank': G_info[1]['pagerank'].get(n,0)} for n in G_info[0].nodes()])
            edges_df = pd.DataFrame([{'supplier1':u,'supplier2':v,'weight':d.get('weight',1)} for u,v,d in G_info[0].edges(data=True)])
            nodes_df.to_sql('graph_nodes', conn, if_exists='replace', index=False)
            edges_df.to_sql('graph_edges', conn, if_exists='replace', index=False)
        print('Wrote results to DB')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--db', default='goszakup_fraud_db.sqlite', help='Путь к SQLite БД')
    parser.add_argument('--sample', type=int, default=2000, help='Лимит выборки лотов для быстрой проверки')
    parser.add_argument('--output_dir', default='unsupervised_outputs', help='Каталог для результатов')
    parser.add_argument('--no_plots', action='store_true', help='Не строить графики')
    parser.add_argument('--write_db', action='store_true', help='Записать результаты в БД')
    parser.add_argument('--min_cooccur', type=int, default=2, help='Минимальный вес co-occuredge для графа')

    args = parser.parse_args()

    conn = sqlite3.connect(args.db)

    print('Loading features...')
    df = get_lot_features(conn, limit=args.sample)
    print('Loaded rows:', len(df))

    X, df_meta, scaler = prepare_features(df)
    print('Prepared features shape:', X.shape)

    print('Running PCA...')
    pca, Xp = run_pca(X, n_components=3)

    print('Running KMeans...')
    kmeans_results = run_kmeans(X, ks=(4,6,8))

    print('Running DBSCAN...')
    # Эпсилон можно подбирать; используем 0.5 как старт
    dbscan, dbscan_labels = run_dbscan(X, eps=0.5, min_samples=5)

    print('Running anomaly detectors...')
    iso, iso_scores, lof, lof_scores = run_anomaly_detectors(X, contamination=0.02)

    print('Building supplier graph (co-participation)...')
    if nx is not None:
        G, gmetrics = build_supplier_graph(conn, limit_buy_ids=args.sample, min_cooccur=args.min_cooccur)
        G_info = (G, gmetrics)
    else:
        G_info = None

    print('Saving results...')
    save_results(args.output_dir, df_meta, kmeans_results, dbscan_labels, iso_scores, lof_scores, G_info, conn if args.write_db else None, write_db=args.write_db)

    conn.close()
    print('Done.')


if __name__ == '__main__':
    main()
