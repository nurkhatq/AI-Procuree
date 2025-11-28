# -*- coding: utf-8 -*-
"""
AI-Procure - Умный чат с двухэтапной обработкой через Gemini
Архитектура: Запрос → Gemini генерирует SQL → Выполняем → Gemini анализирует результаты
"""

import streamlit as st
import pandas as pd
import sqlite3
import time
from datetime import datetime
import google.generativeai as genai
import json

# ============================================================================
# КОНФИГУРАЦИЯ
# ============================================================================
st.set_page_config(
    page_title="AI-Procure 💬",
    page_icon="💬",
    layout="centered",
    initial_sidebar_state="collapsed"
)

# Стили для красивого чата
st.markdown("""
<style>
    /* Основные стили */
    .main-container {
        max-width: 800px;
        margin: 0 auto;
        padding: 20px;
    }
    
    /* Заголовок */
    .app-header {
        text-align: center;
        margin-bottom: 40px;
        padding: 30px 0;
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        border-radius: 20px;
        color: white;
    }
    
    .app-title {
        font-size: 2.8em;
        font-weight: 800;
        margin: 0;
        background: linear-gradient(45deg, #fff, #f0f0f0);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
    }
    
    .app-subtitle {
        font-size: 1.1em;
        opacity: 0.9;
        margin: 10px 0 0 0;
    }
    
    /* Сообщения чата */
    .message-container {
        display: flex;
        margin-bottom: 25px;
        animation: fadeIn 0.3s ease-in;
    }
    
    .user-message {
        justify-content: flex-end;
    }
    
    .assistant-message {
        justify-content: flex-start;
    }
    
    .message-bubble {
        max-width: 70%;
        padding: 18px 22px;
        border-radius: 25px;
        box-shadow: 0 4px 15px rgba(0,0,0,0.1);
        line-height: 1.5;
        position: relative;
    }
    
    .user-bubble {
        background: linear-gradient(135deg, #667eea, #764ba2);
        color: white;
        border-bottom-right-radius: 8px;
    }
    
    .assistant-bubble {
        background: #f8f9fa;
        color: #333;
        border: 1px solid #e9ecef;
        border-bottom-left-radius: 8px;
    }
    
    .message-time {
        font-size: 0.75em;
        opacity: 0.6;
        margin-top: 8px;
        text-align: right;
    }
    
    /* Индикатор ввода */
    .input-container {
        position: fixed;
        bottom: 20px;
        left: 50%;
        transform: translateX(-50%);
        width: 90%;
        max-width: 800px;
        background: white;
        padding: 20px;
        border-radius: 20px;
        box-shadow: 0 -4px 30px rgba(0,0,0,0.1);
        z-index: 1000;
    }
    
    /* Анимации */
    @keyframes fadeIn {
        from { opacity: 0; transform: translateY(10px); }
        to { opacity: 1; transform: translateY(0); }
    }
    
    .typing-indicator {
        display: inline-flex;
        align-items: center;
        color: #666;
        font-style: italic;
    }
    
    .typing-dots {
        display: inline-flex;
        margin-left: 8px;
    }
    
    .typing-dot {
        width: 6px;
        height: 6px;
        border-radius: 50%;
        background: #667eea;
        margin: 0 2px;
        animation: typingAnimation 1.4s infinite ease-in-out;
    }
    
    .typing-dot:nth-child(1) { animation-delay: -0.32s; }
    .typing-dot:nth-child(2) { animation-delay: -0.16s; }
    
    @keyframes typingAnimation {
        0%, 80%, 100% { transform: scale(0.8); opacity: 0.5; }
        40% { transform: scale(1); opacity: 1; }
    }
    
    /* Кнопка отправки */
    .stButton button {
        width: 100%;
        border-radius: 15px;
        height: 54px;
        font-weight: 600;
        background: linear-gradient(135deg, #667eea, #764ba2);
        border: none;
        transition: all 0.3s ease;
    }
    
    .stButton button:hover {
        transform: translateY(-2px);
        box-shadow: 0 6px 20px rgba(102, 126, 234, 0.4);
    }
    
    /* Поле ввода */
    .stTextInput input {
        border-radius: 15px;
        padding: 15px 20px;
        border: 2px solid #e9ecef;
        font-size: 16px;
        transition: all 0.3s ease;
    }
    
    .stTextInput input:focus {
        border-color: #667eea;
        box-shadow: 0 0 0 3px rgba(102, 126, 234, 0.1);
    }
    
    /* Скрываем лишние элементы Streamlit */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header {visibility: hidden;}
</style>
""", unsafe_allow_html=True)

# ============================================================================
# УМНЫЙ АГЕНТ С ПОЛНОЙ СХЕМОЙ БАЗЫ ДАННЫХ
# ============================================================================
class SmartProcurementAgent:
    def __init__(self):
        genai.configure(api_key="YOUR_GOOGLE_GENAI_API_KEY")
        self.model = genai.GenerativeModel('gemini-pro-latest')
        self.db_path = 'goszakup_fraud_db.sqlite'
        self.full_schema = self._get_complete_schema()
        
    def _get_complete_schema(self) -> str:
        """Возвращает ПОЛНУЮ схему базы данных"""
        return """
🎯 ПОЛНАЯ СХЕМА БАЗЫ ДАННЫХ GOSZAKUP_FRAUD_DB.SQLITE

📊 ОСНОВНЫЕ ТАБЛИЦЫ ДАННЫХ:

1. LOTS (100,000+ записей) - Тендеры/лоты
   ⭐ name_ru - название тендера (ОСНОВНОЙ ПОИСК)
   ⭐ amount - сумма тендера в тенге
   ⭐ customer_name_ru - заказчик
   ⭐ customer_bin - БИН заказчика
   ⭐ last_update_date - дата обновления (формат: 2025-11-27)
   ⭐ ref_lot_status_id → REF_LOTS_STATUS.id (статус лота)
   ⭐ ref_trade_methods_id → REF_TRADE_METHODS.code (метод закупки)
   ⭐ trd_buy_id - связь с контрактами
   ⭐ description_ru - описание тендера

2. SUPPLIERS (50,000+ записей) - Поставщики
   ⭐ pid - ID поставщика (ОСНОВНОЙ КЛЮЧ)
   ⭐ bin - БИН поставщика (REAL, использовать printf('%012.0f', bin))
   ⭐ iin - ИИН поставщика (REAL)
   ⭐ name_ru - краткое название
   ⭐ full_name_ru - полное название
   ⭐ parent_subject - БИН родительской компании
   ⭐ country_code → REF_COUNTRIES.code
   ⭐ supplier = 1 - признак поставщика

3. CONTRACTS (80,000+ записей) - Контракты
   ⭐ id - ID контракта
   ⭐ contract_number - номер контракта
   ⭐ contract_sum - сумма контракта
   ⭐ supplier_id → SUPPLIERS.pid
   ⭐ trd_buy_id → LOTS.trd_buy_id
   ⭐ ref_contract_status_id → REF_CONTRACT_STATUS.id
   ⭐ ref_contract_type_id → REF_CONTRACT_TYPE.id
   ⭐ crdate - дата создания

4. FRAUD_PRICE_ANOMALIES (47,682 записи) - Ценовые аномалии
   ⭐ contract_id → CONTRACTS.id
   ⭐ supplier_biin - БИН поставщика
   ⭐ contract_sum - сумма контракта
   ⭐ market_price - рыночная цена
   ⭐ price_deviation_pct - отклонение в %
   ⭐ anomaly_type - 'OVERPRICED'/'UNDERPRICED'
   ⭐ risk_level - 1-3 (низкий-высокий)
   ⭐ is_anomaly = 1 - признак аномалии

5. FRAUD_TIMELINE_ANOMALIES (24,530 записей) - Аномалии сроков
   ⭐ contract_id → CONTRACTS.id
   ⭐ tender_duration_days - срок тендера
   ⭐ execution_duration_days - срок исполнения
   ⭐ tender_deviation_pct - отклонение сроков тендера
   ⭐ execution_deviation_pct - отклонение сроков исполнения
   ⭐ is_critical = 1 - критическая аномалия
   ⭐ is_tender_anomaly = 1 - аномалия тендера

6. BLACKLIST (19,443 записи) - Черный список
   ⭐ supplier_biin - БИН поставщика
   ⭐ supplier_name_ru - название поставщика
   ⭐ kato_list - список регионов

7. TENDERS (100,000+ записей) - Тендеры (дополнительная информация)
   ⭐ number_anno - номер объявления
   ⭐ name_ru - название тендера
   ⭐ total_sum - общая сумма
   ⭐ publish_date - дата публикации
   ⭐ ref_buy_status_id → REF_BUY_STATUS.id

8. ANALYSIS_CLUSTERS (2,000 записей) - ML кластеризация
   ⭐ lot_id → LOTS.id
   ⭐ dbscan_label = -1 - аномалия
   ⭐ isolation_score = 0 - аномалия
   ⭐ lof_score = 0 - аномалия

9. GRAPH_NODES (3,657 записей) - Граф поставщиков
   ⭐ supplier_id → SUPPLIERS.pid
   ⭐ degree - количество связей
   ⭐ pagerank - важность поставщика

10. GRAPH_EDGES (7,363 записи) - Связи поставщиков
    ⭐ supplier1 → SUPPLIERS.pid
    ⭐ supplier2 → SUPPLIERS.pid
    ⭐ weight - вес связи

📋 СПРАВОЧНИКИ (ОБЯЗАТЕЛЬНО ИСПОЛЬЗОВАТЬ ДЛЯ JOIN):

• REF_LOTS_STATUS - статусы лотов
  id → LOTS.ref_lot_status_id, name_ru ('Объявлена', 'Завершена', 'Отменена')

• REF_TRADE_METHODS - методы закупок  
  code → LOTS.ref_trade_methods_id, name_ru ('Аукцион', 'Конкурс', 'Запрос котировок')

• REF_CONTRACT_STATUS - статусы контрактов
  id → CONTRACTS.ref_contract_status_id, name_ru ('Действует', 'Исполнен', 'Расторгнут')

• REF_CONTRACT_TYPE - типы контрактов
  id → CONTRACTS.ref_contract_type_id, name_ru ('Основной', 'Дополнительный')

• REF_BUY_STATUS - статусы закупок
  id → TENDERS.ref_buy_status_id, name_ru

• REF_COUNTRIES - страны
  code → SUPPLIERS.country_code, name_ru

• REF_KATO - регионы Казахстана
  code, name_ru, full_name_ru

🔗 КРИТИЧЕСКИ ВАЖНЫЕ СВЯЗИ:

1. LOTS.trd_buy_id = CONTRACTS.trd_buy_id
2. SUPPLIERS.pid = CONTRACTS.supplier_id  
3. SUPPLIERS.bin = FRAUD_PRICE_ANOMALIES.supplier_biin
4. SUPPLIERS.bin = FRAUD_TIMELINE_ANOMALIES.supplier_biin
5. LOTS.ref_lot_status_id = REF_LOTS_STATUS.id
6. CONTRACTS.ref_contract_status_id = REF_CONTRACT_STATUS.id

⚡ ПРАВИЛА РАБОТЫ С БАЗОЙ:

1. ДАТЫ: текущий период - ноябрь 2025 года, используй last_update_date >= '2025-11-01'
2. БИН: всегда используй printf('%012.0f', bin) для отображения
3. ПОИСК: для поиска компании WHERE bin = X OR iin = X OR parent_subject = X
4. JOIN: всегда делай LEFT JOIN со справочниками для читаемых названий
5. ЛИМИТЫ: используй LIMIT 20-50 для больших выборок
6. СОРТИРОВКА: ORDER BY amount DESC / contract_sum DESC для показа крупных сумм

🎯 ТИПОВЫЕ СЦЕНАРИИ ЗАПРОСОВ:

1. Поиск тендеров по категории
2. Анализ поставщика по БИН  
3. Поиск аномалий и мошенничества
4. Статистика по заказчикам
5. Проверка черного списка
6. Анализ связей между поставщиками
7. Сравнение цен и сроков
"""

    def _extract_bin_from_query(self, user_query: str) -> str:
        """Извлекает БИН из запроса пользователя"""
        import re
        bin_match = re.search(r'\b\d{12}\b', user_query)
        return bin_match.group() if bin_match else None

    def generate_sql_queries(self, user_query: str) -> dict:
        """Генерирует SQL запросы через Gemini с полной схемой"""
        
        bin_number = self._extract_bin_from_query(user_query)
        
        bin_context = ""
        if bin_number:
            bin_context = f"""
🎯 ОБНАРУЖЕН БИН В ЗАПРОСЕ: {bin_number}

ДЛЯ РАБОТЫ С БИН ИСПОЛЬЗУЙ:
• Поиск компании: SELECT FROM SUPPLIERS WHERE bin = {bin_number} OR iin = {bin_number}
• Тендеры компании: JOIN SUPPLIERS → CONTRACTS → LOTS
• Проверка мошенничества: JOIN с FRAUD_PRICE_ANOMALIES и FRAUD_TIMELINE_ANOMALIES
• Проверка черного списка: SELECT FROM BLACKLIST WHERE supplier_biin = {bin_number}
"""

        prompt = f"""
Ты - senior SQL разработчик с опытом анализа госзакупок.

{self.full_schema}

{bin_context}

💬 ЗАПРОС ПОЛЬЗОВАТЕЛЯ: "{user_query}"

🎯 СГЕНЕРИРУЙ 3-5 ОПТИМАЛЬНЫХ SQL ЗАПРОСОВ ДЛЯ ПОЛНОГО АНАЛИЗА:

⚡ ПРАВИЛА ГЕНЕРАЦИИ:
1. Используй ВСЕ доступные таблицы из схемы выше
2. Всегда делай JOIN со справочниками для читаемых названий
3. Для БИН: printf('%012.0f', bin) as bin_str
4. Ограничивай выборку: LIMIT 20-30 записей
5. Сортируй по суммам DESC или датам DESC
6. Включай ключевые колонки: названия, суммы, даты, статусы

📊 ПРИМЕРЫ ОПТИМАЛЬНЫХ ЗАПРОСОВ:

1. 🔍 ПОИСК ТЕНДЕРОВ С JOIN:
   SELECT l.name_ru, l.amount, l.customer_name_ru, rls.name_ru as status_name
   FROM LOTS l
   LEFT JOIN REF_LOTS_STATUS rls ON l.ref_lot_status_id = rls.id
   WHERE l.name_ru LIKE '%keyword%' AND l.last_update_date >= '2025-11-01'
   ORDER BY l.amount DESC LIMIT 20

2. 👥 ПОЛНЫЙ АНАЛИЗ КОМПАНИИ ПО БИН:
   SELECT s.name_ru, printf('%012.0f', s.bin) as bin_str, 
          COUNT(c.id) as contracts_count, SUM(c.contract_sum) as total_contracts
   FROM SUPPLIERS s
   LEFT JOIN CONTRACTS c ON s.pid = c.supplier_id
   WHERE s.bin = 123456789012
   GROUP BY s.pid

3. ⚠️ ПРОВЕРКА МОШЕННИЧЕСТВА:
   SELECT s.name_ru, fpa.anomaly_type, fpa.price_deviation_pct, fta.is_critical
   FROM SUPPLIERS s
   LEFT JOIN FRAUD_PRICE_ANOMALIES fpa ON (s.bin = fpa.supplier_biin)
   LEFT JOIN FRAUD_TIMELINE_ANOMALIES fta ON (s.bin = fta.supplier_biin)
   WHERE s.bin = 123456789012 AND (fpa.is_anomaly = 1 OR fta.is_critical = 1)

4. 📈 СТАТИСТИКА ПО ЗАКАЗЧИКАМ:
   SELECT customer_name_ru, COUNT(*) as tender_count, SUM(amount) as total_amount
   FROM LOTS 
   WHERE name_ru LIKE '%keyword%' AND last_update_date >= '2025-11-01'
   GROUP BY customer_name_ru
   ORDER BY total_amount DESC
   LIMIT 10

5. 🔗 АНАЛИЗ СВЯЗЕЙ ПОСТАВЩИКОВ:
   SELECT s1.name_ru as supplier1, s2.name_ru as supplier2, ge.weight
   FROM GRAPH_EDGES ge
   JOIN SUPPLIERS s1 ON ge.supplier1 = s1.pid
   JOIN SUPPLIERS s2 ON ge.supplier2 = s2.pid
   WHERE ge.weight > 5
   ORDER BY ge.weight DESC
   LIMIT 15

🎪 ВЕРНИ JSON С 3-5 ЗАПРОСАМИ:
{{
    "queries": [
        {{
            "sql": "SELECT ...",
            "description": "Краткое описание что ищем"
        }},
        {{
            "sql": "SELECT ...", 
            "description": "Дополнительный анализ"
        }},
        {{
            "sql": "SELECT ...",
            "description": "Проверка рисков"
        }}
    ]
}}
"""
        try:
            response = self.model.generate_content(prompt)
            result_text = response.text.strip()
            
            # Извлекаем JSON
            if '```json' in result_text:
                result_text = result_text.split('```json')[1].split('```')[0].strip()
            elif '```' in result_text:
                result_text = result_text.split('```')[1].split('```')[0].strip()
                
            result = json.loads(result_text)
            
            # Ограничиваем до 5 запросов максимум
            if len(result.get('queries', [])) > 5:
                result['queries'] = result['queries'][:5]
                
            return result
            
        except Exception as e:
            print(f"Error generating SQL: {e}")
            return {"queries": [], "error": str(e)}

    def execute_sql(self, sql_query: str) -> pd.DataFrame:
        """Выполняет SQL запрос и возвращает данные"""
        try:
            conn = sqlite3.connect(self.db_path)
            df = pd.read_sql_query(sql_query, conn)
            conn.close()
            return df
        except Exception as e:
            print(f"SQL Error: {e}")
            print(f"Problematic SQL: {sql_query}")
            return pd.DataFrame()

    def analyze_results(self, user_query: str, results: list) -> str:
        """Анализирует результаты через Gemini"""
        
        # Формируем контекст с реальными данными
        context = f"🎯 ЗАПРОС ПОЛЬЗОВАТЕЛЯ: {user_query}\n\n"
        context += "📊 РЕЗУЛЬТАТЫ ИЗ БАЗЫ ДАННЫХ:\n\n"
        
        total_records = 0
        has_data = False
        
        for i, result in enumerate(results, 1):
            if not result['data'].empty:
                df = result['data']
                total_records += len(df)
                has_data = True
                context += f"🔍 {result.get('description', f'Запрос {i}')}:\n"
                context += f"   Найдено записей: {len(df)}\n"
                
                # Показываем ключевые данные
                if len(df) > 0:
                    # Берем только первые 8 колонок для читаемости
                    display_cols = df.columns[:8] if len(df.columns) > 8 else df.columns
                    sample_df = df[display_cols].head(8)
                    context += sample_df.to_string(index=False) + "\n\n"
                else:
                    context += "   Данные не найдены\n\n"
        
        if not has_data:
            return "🔍 По вашему запросу не найдено данных в базе. Попробуйте:\n• Изменить формулировку\n• Проверить правильность БИН\n• Использовать другие ключевые слова"

        prompt = f"""
Ты - ведущий аналитик госзакупок с доступом к реальным данным.

{context}

🎯 ПРОАНАЛИЗИРУЙ РЕЗУЛЬТАТЫ И ДАЙ РАЗВЕРНУТЫЙ ОТВЕТ:

**📈 Основные выводы:**
- Ключевые найденные тендеры/компании/контракты
- Суммарные показатели и статистика
- Важные закономерности

**⚠️ Анализ рисков:**
- Признаки мошенничества или аномалий
- Наличие в черном списке
- Подозрительные цены или сроки

**💡 Рекомендации:**
- Дальнейшие действия на основе данных
- Какие дополнительные проверки нужны
- На что обратить внимание

**🔢 Конкретные цифры:**
- Форматируй суммы: 1,250,000 → 1.25 млн тенге
- Указывай проценты отклонений
- Выделяй **критические показатели**

Используй ТОЛЬКО реальные данные из таблиц выше. Будь максимально конкретным и полезным.
"""
        try:
            response = self.model.generate_content(prompt)
            return response.text
        except Exception as e:
            return f"✅ Анализ завершен. Обработано {len(results)} запросов, найдено {total_records} записей."

    def process_query(self, user_query: str) -> str:
        """Основной метод обработки запроса"""
        
        # Этап 1: Генерация SQL
        sql_plan = self.generate_sql_queries(user_query)
        if not sql_plan.get('queries'):
            return "❌ Не удалось сгенерировать подходящие запросы к базе данных."
        
        # Этап 2: Выполнение SQL
        results = []
        for query_info in sql_plan['queries']:
            sql = query_info['sql']
            print(f"🚀 Выполняем SQL: {query_info.get('description', 'Запрос')}")
            df = self.execute_sql(sql)
            results.append({
                'description': query_info.get('description', 'Запрос'),
                'data': df,
                'sql': sql
            })
        
        # Этап 3: Анализ результатов
        return self.analyze_results(user_query, results)

# ============================================================================
# КОМПОНЕНТЫ ИНТЕРФЕЙСА
# ============================================================================

def render_message(message: str, is_user: bool, timestamp: datetime):
    """Рендерит одно сообщение чата"""
    
    if is_user:
        container_class = "message-container user-message"
        bubble_class = "message-bubble user-bubble"
    else:
        container_class = "message-container assistant-message" 
        bubble_class = "message-bubble assistant-bubble"
    
    time_str = timestamp.strftime("%H:%M")
    
    st.markdown(f"""
    <div class="{container_class}">
        <div class="{bubble_class}">
            {message}
            <div class="message-time">{time_str}</div>
        </div>
    </div>
    """, unsafe_allow_html=True)

def render_typing_indicator():
    """Показывает индикатор набора сообщения"""
    st.markdown("""
    <div class="message-container assistant-message">
        <div class="message-bubble assistant-bubble">
            <div class="typing-indicator">
                AI анализирует базу данных
                <div class="typing-dots">
                    <div class="typing-dot"></div>
                    <div class="typing-dot"></div>
                    <div class="typing-dot"></div>
                </div>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)

def render_chat_input():
    """Рендерит поле ввода внизу экрана"""
    
    st.markdown('<div class="input-container">', unsafe_allow_html=True)
    
    col1, col2 = st.columns([4, 1])
    
    with col1:
        user_input = st.text_input(
            "Ваш вопрос о тендерах...",
            key="user_input",
            label_visibility="collapsed",
            placeholder="Например: Какие закупки по IT услугам были в этом месяце?"
        )
    
    with col2:
        send_button = st.button("➤", use_container_width=True)
    
    st.markdown('</div>', unsafe_allow_html=True)
    
    return user_input, send_button

# ============================================================================
# ГЛАВНАЯ ФУНКЦИЯ
# ============================================================================

def main():
    # Инициализация session state
    if 'chat_history' not in st.session_state:
        st.session_state.chat_history = []
    
    if 'agent' not in st.session_state:
        st.session_state.agent = SmartProcurementAgent()
    
    if 'processing' not in st.session_state:
        st.session_state.processing = False
    
    # Основной контейнер
    st.markdown('<div class="main-container">', unsafe_allow_html=True)
    
    # Заголовок приложения
    st.markdown("""
    <div class="app-header">
        <h1 class="app-title">AI-Procure</h1>
        <p class="app-subtitle">Умный анализ госзакупок Казахстана</p>
    </div>
    """, unsafe_allow_html=True)
    
    # Область чата
    chat_container = st.container()
    
    # Поле ввода (фиксированное внизу)
    user_input, send_clicked = render_chat_input()
    
    # Обработка отправки сообщения
    if send_clicked and user_input.strip() and not st.session_state.processing:
        # Добавляем сообщение пользователя в историю
        user_message = {
            'text': user_input,
            'is_user': True,
            'timestamp': datetime.now()
        }
        st.session_state.chat_history.append(user_message)
        
        # Устанавливаем флаг обработки
        st.session_state.processing = True
        st.session_state.current_query = user_input
        st.rerun()
    
    # Обработка AI-ответа (после добавления сообщения пользователя)
    if (st.session_state.get('processing') and 
        st.session_state.chat_history and 
        st.session_state.chat_history[-1]['is_user']):
        
        # Показываем историю чата до текущего момента
        with chat_container:
            for msg in st.session_state.chat_history[:-1]:
                render_message(msg['text'], msg['is_user'], msg['timestamp'])
            
            # Показываем последнее сообщение пользователя
            last_msg = st.session_state.chat_history[-1]
            render_message(last_msg['text'], last_msg['is_user'], last_msg['timestamp'])
            
            # Показываем индикатор набора
            render_typing_indicator()
        
        # Генерируем ответ AI через двухэтапную обработку
        try:
            ai_response = st.session_state.agent.process_query(st.session_state.current_query)
            
            # Добавляем ответ AI в историю
            ai_message = {
                'text': ai_response,
                'is_user': False, 
                'timestamp': datetime.now()
            }
            st.session_state.chat_history.append(ai_message)
            
        except Exception as e:
            error_message = {
                'text': f"❌ Ошибка обработки: {str(e)}",
                'is_user': False,
                'timestamp': datetime.now()
            }
            st.session_state.chat_history.append(error_message)
        
        # Сбрасываем флаг обработки
        st.session_state.processing = False
        st.rerun()
    
    # Обычное отображение истории чата
    else:
        with chat_container:
            for msg in st.session_state.chat_history:
                render_message(msg['text'], msg['is_user'], msg['timestamp'])
            
            # Если идет обработка, показываем индикатор
            if st.session_state.processing:
                render_typing_indicator()
    
    # Пустое пространство для отступа от фиксированного поля ввода
    st.markdown('<div style="height: 100px;"></div>', unsafe_allow_html=True)
    
    st.markdown('</div>', unsafe_allow_html=True)

if __name__ == "__main__":
    main()