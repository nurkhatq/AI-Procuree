#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
UNSUPERVISED LEARNING ДЛЯ ДЕТЕКЦИИ РИСКОВ
- Anomaly Detection (Isolation Forest)
- Clustering (KMeans, DBSCAN)
- Silhouette Score для оценки
"""

import pandas as pd
import numpy as np
import sqlite3
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import IsolationForest
from sklearn.cluster import KMeans, DBSCAN
from sklearn.decomposition import PCA
from sklearn.metrics import silhouette_score, silhouette_samples
import warnings
import sys
import io
warnings.filterwarnings('ignore')

# Windows encoding fix
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

plt.style.use('seaborn-v0_8-darkgrid')
sns.set_palette("husl")

class UnsupervisedRiskDetector:
    """Unsupervised ML для детекции рисков в госзакупках"""

    def __init__(self, db_path='goszakup_data.db'):
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path)
        self.scaler = StandardScaler()

        # Данные
        self.suppliers_features = None
        self.tenders_features = None

        # Модели
        self.isolation_forest = None
        self.kmeans = None
        self.dbscan = None

        # Результаты
        self.results = {}

    def create_supplier_features(self):
        """Создание фичей для поставщиков"""
        print("="*80)
        print("🔧 FEATURE ENGINEERING - ПОСТАВЩИКИ")
        print("="*80)

        # Базовые данные поставщика
        query = """
        SELECT
            s.pid as supplier_id,
            s.bin,
            s.name_ru,

            -- Активность
            COUNT(DISTINCT a.id) as applications_count,
            COUNT(DISTINCT c.id) as contracts_count,
            COUNT(DISTINCT act.id) as acts_count,

            -- Финансовые показатели
            COALESCE(SUM(c.contract_sum), 0) as total_contract_sum,
            COALESCE(AVG(c.contract_sum), 0) as avg_contract_sum,

            -- Качество исполнения
            COALESCE(SUM(act.sum_fine), 0) as total_fines,
            COALESCE(AVG(act.day_overdue), 0) as avg_days_overdue,
            COALESCE(SUM(CASE WHEN act.day_overdue > 0 THEN 1 ELSE 0 END), 0) as delayed_acts,

            -- Риск-индикаторы
            CASE WHEN b.supplier_biin IS NOT NULL THEN 1 ELSE 0 END as is_blacklisted

        FROM suppliers s
        LEFT JOIN applications a ON s.pid = a.supplier_id
        LEFT JOIN contracts c ON s.pid = c.supplier_id
        LEFT JOIN acts act ON s.pid = act.supplier_id
        LEFT JOIN blacklist b ON s.bin = b.supplier_biin
        GROUP BY s.pid
        HAVING applications_count > 0
        """

        df = pd.read_sql(query, self.conn)
        print(f"✅ Загружено поставщиков: {len(df):,}")

        # Дополнительные фичи
        df['win_rate'] = df['contracts_count'] / (df['applications_count'] + 1)
        df['execution_rate'] = df['acts_count'] / (df['contracts_count'] + 1)
        df['fine_per_contract'] = df['total_fines'] / (df['contracts_count'] + 1)
        df['delay_rate'] = df['delayed_acts'] / (df['acts_count'] + 1)

        # Activity level
        df['activity_score'] = np.log1p(df['applications_count'])
        df['financial_volume'] = np.log1p(df['total_contract_sum'])

        print(f"\n📊 Созданные фичи:")
        for col in df.columns:
            if col not in ['supplier_id', 'bin', 'name_ru']:
                print(f"  - {col}")

        self.suppliers_features = df
        return df

    def create_tender_features(self):
        """Создание фичей для тендеров"""
        print("\n" + "="*80)
        print("🔧 FEATURE ENGINEERING - ТЕНДЕРЫ")
        print("="*80)

        query = """
        SELECT
            l.id as tender_id,
            l.lot_number,
            l.amount,
            l.customer_name_ru,
            l.dumping,
            l.consulting_services,
            l.is_construction_work,

            -- Конкуренция
            COUNT(DISTINCT a.id) as bidders_count,

            -- Статусы
            l.ref_lot_status_id,

            -- Временные характеристики
            julianday(l.index_date) - julianday('2025-01-01') as days_from_start

        FROM lots l
        LEFT JOIN applications a ON l.trd_buy_id = a.buy_id
        GROUP BY l.id
        """

        df = pd.read_sql(query, self.conn)
        print(f"✅ Загружено тендеров: {len(df):,}")

        # Дополнительные фичи
        df['is_round_sum'] = df['amount'].apply(
            lambda x: 1 if x in [100000, 500000, 1000000, 5000000, 10000000, 50000000] else 0
        )

        df['no_competition'] = (df['bidders_count'] <= 1).astype(int)
        df['high_competition'] = (df['bidders_count'] >= 5).astype(int)

        df['amount_log'] = np.log1p(df['amount'])

        print(f"\n📊 Созданные фичи:")
        for col in df.columns:
            if col not in ['tender_id', 'lot_number', 'customer_name_ru']:
                print(f"  - {col}")

        self.tenders_features = df
        return df

    def detect_anomalies_suppliers(self):
        """Anomaly Detection для поставщиков (Isolation Forest)"""
        print("\n" + "="*80)
        print("🚨 ANOMALY DETECTION - ПОСТАВЩИКИ (Isolation Forest)")
        print("="*80)

        df = self.suppliers_features.copy()

        # Выбираем фичи для детекции
        feature_cols = [
            'applications_count', 'contracts_count', 'acts_count',
            'total_contract_sum', 'avg_contract_sum',
            'total_fines', 'avg_days_overdue', 'delayed_acts',
            'is_blacklisted', 'win_rate', 'execution_rate',
            'fine_per_contract', 'delay_rate',
            'activity_score', 'financial_volume'
        ]

        X = df[feature_cols].fillna(0)
        X_scaled = self.scaler.fit_transform(X)

        # Isolation Forest
        print(f"\n🤖 Обучение Isolation Forest...")
        self.isolation_forest = IsolationForest(
            contamination=0.1,  # 10% аномалий
            random_state=42,
            n_estimators=100
        )

        anomaly_labels = self.isolation_forest.fit_predict(X_scaled)
        anomaly_scores = self.isolation_forest.score_samples(X_scaled)

        # -1 = аномалия, 1 = нормальный
        df['is_anomaly'] = (anomaly_labels == -1).astype(int)
        df['anomaly_score'] = anomaly_scores

        anomaly_count = (anomaly_labels == -1).sum()
        normal_count = (anomaly_labels == 1).sum()

        print(f"\n📊 Результаты:")
        print(f"  Нормальных поставщиков: {normal_count:,} ({normal_count/len(df)*100:.1f}%)")
        print(f"  Аномальных поставщиков: {anomaly_count:,} ({anomaly_count/len(df)*100:.1f}%)")

        # Топ аномальных
        print(f"\n🚨 ТОП-10 самых аномальных поставщиков:")
        top_anomalies = df[df['is_anomaly'] == 1].nsmallest(10, 'anomaly_score')
        for idx, row in top_anomalies.iterrows():
            print(f"  {row['name_ru'][:50]}")
            print(f"    Score: {row['anomaly_score']:.3f}")
            print(f"    Contracts: {row['contracts_count']:.0f}, Fines: {row['total_fines']:,.0f}, Blacklist: {row['is_blacklisted']}")

        self.suppliers_features = df
        self.results['suppliers_anomalies'] = {
            'total': len(df),
            'anomalies': anomaly_count,
            'normal': normal_count,
            'anomaly_rate': anomaly_count / len(df)
        }

        return df

    def cluster_suppliers(self, n_clusters=4):
        """Кластеризация поставщиков (KMeans)"""
        print("\n" + "="*80)
        print(f"📊 CLUSTERING - ПОСТАВЩИКИ (KMeans, k={n_clusters})")
        print("="*80)

        df = self.suppliers_features.copy()

        feature_cols = [
            'applications_count', 'contracts_count', 'acts_count',
            'total_contract_sum', 'avg_contract_sum',
            'total_fines', 'avg_days_overdue', 'delayed_acts',
            'is_blacklisted', 'win_rate', 'execution_rate',
            'fine_per_contract', 'delay_rate',
            'activity_score', 'financial_volume'
        ]

        X = df[feature_cols].fillna(0)
        X_scaled = self.scaler.fit_transform(X)

        # KMeans
        print(f"\n🤖 Обучение KMeans...")
        self.kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
        cluster_labels = self.kmeans.fit_predict(X_scaled)

        df['cluster'] = cluster_labels

        # Silhouette Score
        silhouette_avg = silhouette_score(X_scaled, cluster_labels)
        print(f"\n📊 Silhouette Score: {silhouette_avg:.4f}")

        if silhouette_avg > 0.5:
            print(f"   ✅ ОТЛИЧНО! Кластеры хорошо разделены")
        elif silhouette_avg > 0.3:
            print(f"   ✅ ХОРОШО! Кластеры умеренно разделены")
        else:
            print(f"   ⚠️ Слабое разделение кластеров")

        # Анализ кластеров
        print(f"\n📊 Распределение по кластерам:")
        for cluster_id in range(n_clusters):
            cluster_data = df[df['cluster'] == cluster_id]
            print(f"\n  Кластер {cluster_id}: {len(cluster_data):,} поставщиков")
            print(f"    Средний win_rate: {cluster_data['win_rate'].mean():.3f}")
            print(f"    Средний execution_rate: {cluster_data['execution_rate'].mean():.3f}")
            print(f"    Штрафы (средн): {cluster_data['total_fines'].mean():,.0f} тенге")
            print(f"    В черном списке: {cluster_data['is_blacklisted'].sum()}")
            print(f"    Аномалии: {cluster_data['is_anomaly'].sum()}")

        # Интерпретация кластеров
        print(f"\n🎯 ИНТЕРПРЕТАЦИЯ КЛАСТЕРОВ:")
        cluster_profiles = self._interpret_clusters(df, n_clusters)

        self.suppliers_features = df
        self.results['suppliers_clustering'] = {
            'n_clusters': n_clusters,
            'silhouette_score': silhouette_avg,
            'cluster_sizes': df['cluster'].value_counts().to_dict(),
            'cluster_profiles': cluster_profiles
        }

        return df, silhouette_avg

    def _interpret_clusters(self, df, n_clusters):
        """Интерпретация кластеров"""
        profiles = {}

        for cluster_id in range(n_clusters):
            cluster_data = df[df['cluster'] == cluster_id]

            # Характеристики
            avg_win = cluster_data['win_rate'].mean()
            avg_exec = cluster_data['execution_rate'].mean()
            avg_fines = cluster_data['total_fines'].mean()
            blacklist_pct = cluster_data['is_blacklisted'].mean()
            anomaly_pct = cluster_data['is_anomaly'].mean()

            # Определяем профиль
            if blacklist_pct > 0.5 or anomaly_pct > 0.5:
                profile = "🚨 ВЫСОКИЙ РИСК"
            elif avg_fines > 1000000 or avg_exec < 0.5:
                profile = "⚠️ СРЕДНИЙ РИСК"
            elif avg_win > 0.3 and avg_exec > 0.7:
                profile = "✅ НАДЕЖНЫЕ"
            else:
                profile = "📊 ОБЫЧНЫЕ"

            profiles[cluster_id] = profile
            print(f"  Кластер {cluster_id}: {profile}")

        return profiles

    def detect_anomalies_tenders(self):
        """Anomaly Detection для тендеров"""
        print("\n" + "="*80)
        print("🚨 ANOMALY DETECTION - ТЕНДЕРЫ (Isolation Forest)")
        print("="*80)

        df = self.tenders_features.copy()

        feature_cols = [
            'amount_log', 'bidders_count', 'dumping',
            'consulting_services', 'is_construction_work',
            'is_round_sum', 'no_competition', 'high_competition',
            'days_from_start'
        ]

        X = df[feature_cols].fillna(0)
        X_scaled = StandardScaler().fit_transform(X)

        # Isolation Forest
        print(f"\n🤖 Обучение Isolation Forest...")
        iso_forest = IsolationForest(
            contamination=0.05,  # 5% аномалий
            random_state=42,
            n_estimators=100
        )

        anomaly_labels = iso_forest.fit_predict(X_scaled)
        anomaly_scores = iso_forest.score_samples(X_scaled)

        df['is_anomaly'] = (anomaly_labels == -1).astype(int)
        df['anomaly_score'] = anomaly_scores

        anomaly_count = (anomaly_labels == -1).sum()
        normal_count = (anomaly_labels == 1).sum()

        print(f"\n📊 Результаты:")
        print(f"  Нормальных тендеров: {normal_count:,} ({normal_count/len(df)*100:.1f}%)")
        print(f"  Аномальных тендеров: {anomaly_count:,} ({anomaly_count/len(df)*100:.1f}%)")

        # Топ аномальных
        print(f"\n🚨 ТОП-10 самых подозрительных тендеров:")
        top_anomalies = df[df['is_anomaly'] == 1].nsmallest(10, 'anomaly_score')
        for idx, row in top_anomalies.iterrows():
            print(f"  {row['lot_number']}")
            print(f"    Сумма: {row['amount']:,.0f} тенге")
            print(f"    Участников: {row['bidders_count']:.0f}")
            print(f"    Круглая сумма: {row['is_round_sum']}, Нет конкуренции: {row['no_competition']}")

        self.tenders_features = df
        self.results['tenders_anomalies'] = {
            'total': len(df),
            'anomalies': anomaly_count,
            'normal': normal_count,
            'anomaly_rate': anomaly_count / len(df)
        }

        return df

    def cluster_tenders(self, n_clusters=3):
        """Кластеризация тендеров"""
        print("\n" + "="*80)
        print(f"📊 CLUSTERING - ТЕНДЕРЫ (KMeans, k={n_clusters})")
        print("="*80)

        df = self.tenders_features.copy()

        feature_cols = [
            'amount_log', 'bidders_count', 'dumping',
            'consulting_services', 'is_construction_work',
            'is_round_sum', 'no_competition', 'high_competition',
            'days_from_start'
        ]

        X = df[feature_cols].fillna(0)
        X_scaled = StandardScaler().fit_transform(X)

        # KMeans
        kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
        cluster_labels = kmeans.fit_predict(X_scaled)

        df['cluster'] = cluster_labels

        # Silhouette Score
        silhouette_avg = silhouette_score(X_scaled, cluster_labels)
        print(f"\n📊 Silhouette Score: {silhouette_avg:.4f}")

        # Анализ кластеров
        print(f"\n📊 Распределение по кластерам:")
        for cluster_id in range(n_clusters):
            cluster_data = df[df['cluster'] == cluster_id]
            print(f"\n  Кластер {cluster_id}: {len(cluster_data):,} тендеров")
            print(f"    Средняя сумма: {cluster_data['amount'].mean():,.0f} тенге")
            print(f"    Средняя конкуренция: {cluster_data['bidders_count'].mean():.2f}")
            print(f"    Круглые суммы: {cluster_data['is_round_sum'].sum()}")
            print(f"    Без конкуренции: {cluster_data['no_competition'].sum()}")
            print(f"    Аномалии: {cluster_data['is_anomaly'].sum()}")

        self.tenders_features = df
        self.results['tenders_clustering'] = {
            'n_clusters': n_clusters,
            'silhouette_score': silhouette_avg,
            'cluster_sizes': df['cluster'].value_counts().to_dict()
        }

        return df, silhouette_avg

    def visualize_results(self):
        """Визуализация результатов"""
        print("\n" + "="*80)
        print("📊 ВИЗУАЛИЗАЦИЯ РЕЗУЛЬТАТОВ")
        print("="*80)

        # Figure 1: Suppliers clustering (PCA)
        if self.suppliers_features is not None:
            fig, axes = plt.subplots(1, 2, figsize=(16, 6))

            # Prepare data
            feature_cols = [
                'applications_count', 'contracts_count', 'acts_count',
                'total_contract_sum', 'total_fines', 'win_rate', 'execution_rate'
            ]
            X = self.suppliers_features[feature_cols].fillna(0)
            X_scaled = StandardScaler().fit_transform(X)

            # PCA
            pca = PCA(n_components=2, random_state=42)
            X_pca = pca.fit_transform(X_scaled)

            # Plot 1: Anomalies
            scatter1 = axes[0].scatter(
                X_pca[:, 0], X_pca[:, 1],
                c=self.suppliers_features['is_anomaly'],
                cmap='coolwarm',
                alpha=0.6,
                s=30
            )
            axes[0].set_title('Поставщики: Anomaly Detection (PCA)', fontsize=14, weight='bold')
            axes[0].set_xlabel(f'PC1 ({pca.explained_variance_ratio_[0]:.1%})')
            axes[0].set_ylabel(f'PC2 ({pca.explained_variance_ratio_[1]:.1%})')
            plt.colorbar(scatter1, ax=axes[0], label='Аномалия (1=да)')

            # Plot 2: Clusters
            scatter2 = axes[1].scatter(
                X_pca[:, 0], X_pca[:, 1],
                c=self.suppliers_features['cluster'],
                cmap='viridis',
                alpha=0.6,
                s=30
            )
            axes[1].set_title('Поставщики: Кластеризация (PCA)', fontsize=14, weight='bold')
            axes[1].set_xlabel(f'PC1 ({pca.explained_variance_ratio_[0]:.1%})')
            axes[1].set_ylabel(f'PC2 ({pca.explained_variance_ratio_[1]:.1%})')
            plt.colorbar(scatter2, ax=axes[1], label='Кластер')

            plt.tight_layout()
            plt.savefig('unsupervised_suppliers.png', dpi=150, bbox_inches='tight')
            print(f"✅ Сохранено: unsupervised_suppliers.png")
            plt.close()

        # Figure 2: Tenders clustering
        if self.tenders_features is not None:
            fig, axes = plt.subplots(1, 2, figsize=(16, 6))

            feature_cols = [
                'amount_log', 'bidders_count', 'is_round_sum',
                'no_competition', 'dumping'
            ]
            X = self.tenders_features[feature_cols].fillna(0)
            X_scaled = StandardScaler().fit_transform(X)

            pca = PCA(n_components=2, random_state=42)
            X_pca = pca.fit_transform(X_scaled)

            # Plot 1: Anomalies
            scatter1 = axes[0].scatter(
                X_pca[:, 0], X_pca[:, 1],
                c=self.tenders_features['is_anomaly'],
                cmap='coolwarm',
                alpha=0.6,
                s=20
            )
            axes[0].set_title('Тендеры: Anomaly Detection (PCA)', fontsize=14, weight='bold')
            axes[0].set_xlabel(f'PC1 ({pca.explained_variance_ratio_[0]:.1%})')
            axes[0].set_ylabel(f'PC2 ({pca.explained_variance_ratio_[1]:.1%})')
            plt.colorbar(scatter1, ax=axes[0], label='Аномалия (1=да)')

            # Plot 2: Clusters
            scatter2 = axes[1].scatter(
                X_pca[:, 0], X_pca[:, 1],
                c=self.tenders_features['cluster'],
                cmap='viridis',
                alpha=0.6,
                s=20
            )
            axes[1].set_title('Тендеры: Кластеризация (PCA)', fontsize=14, weight='bold')
            axes[1].set_xlabel(f'PC1 ({pca.explained_variance_ratio_[0]:.1%})')
            axes[1].set_ylabel(f'PC2 ({pca.explained_variance_ratio_[1]:.1%})')
            plt.colorbar(scatter2, ax=axes[1], label='Кластер')

            plt.tight_layout()
            plt.savefig('unsupervised_tenders.png', dpi=150, bbox_inches='tight')
            print(f"✅ Сохранено: unsupervised_tenders.png")
            plt.close()

    def save_results(self):
        """Сохранение результатов"""
        print("\n" + "="*80)
        print("💾 СОХРАНЕНИЕ РЕЗУЛЬТАТОВ")
        print("="*80)

        # Save suppliers results
        if self.suppliers_features is not None:
            self.suppliers_features.to_csv(
                'unsupervised_suppliers_results.csv',
                index=False,
                encoding='utf-8-sig'
            )
            print(f"✅ Сохранено: unsupervised_suppliers_results.csv")

        # Save tenders results
        if self.tenders_features is not None:
            self.tenders_features.to_csv(
                'unsupervised_tenders_results.csv',
                index=False,
                encoding='utf-8-sig'
            )
            print(f"✅ Сохранено: unsupervised_tenders_results.csv")

        # Save metrics
        import json
        with open('unsupervised_metrics.json', 'w', encoding='utf-8') as f:
            json.dump(self.results, f, ensure_ascii=False, indent=2)
        print(f"✅ Сохранено: unsupervised_metrics.json")

    def run_full_analysis(self):
        """Запуск полного анализа"""
        print("\n")
        print("🚀 " + "="*74 + " 🚀")
        print("🚀 " + " "*10 + "UNSUPERVISED LEARNING - РИСК ДЕТЕКЦИЯ" + " "*24 + "🚀")
        print("🚀 " + "="*74 + " 🚀")
        print("\n")

        # Suppliers
        print("\n🔷 АНАЛИЗ ПОСТАВЩИКОВ 🔷")
        self.create_supplier_features()
        self.detect_anomalies_suppliers()
        self.cluster_suppliers(n_clusters=4)

        # Tenders
        print("\n🔶 АНАЛИЗ ТЕНДЕРОВ 🔶")
        self.create_tender_features()
        self.detect_anomalies_tenders()
        self.cluster_tenders(n_clusters=3)

        # Visualize
        self.visualize_results()

        # Save
        self.save_results()

        # Summary
        print("\n" + "="*80)
        print("✅ UNSUPERVISED LEARNING ЗАВЕРШЕН!")
        print("="*80)
        print(f"\n📊 ИТОГОВЫЕ МЕТРИКИ:")
        print(f"\nПоставщики:")
        print(f"  Silhouette Score: {self.results['suppliers_clustering']['silhouette_score']:.4f}")
        print(f"  Аномалий найдено: {self.results['suppliers_anomalies']['anomalies']:,}")
        print(f"\nТендеры:")
        print(f"  Silhouette Score: {self.results['tenders_clustering']['silhouette_score']:.4f}")
        print(f"  Аномалий найдено: {self.results['tenders_anomalies']['anomalies']:,}")

        self.conn.close()

def main():
    detector = UnsupervisedRiskDetector()
    detector.run_full_analysis()

if __name__ == '__main__':
    main()
