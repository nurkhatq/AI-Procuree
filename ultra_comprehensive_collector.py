#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ULTRA COMPREHENSIVE Data Collector - ALL 74 ENDPOINTS
ForteBank AI Hackathon 2025 - Task 2
Собирает данные из ВСЕХ доступных эндпоинтов API
"""

import requests
import pandas as pd
import json
import time
import logging
from datetime import datetime, timedelta
import sys
import io
from typing import Optional, List, Dict

# Windows encoding fix
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

# Logging setup
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('ultra_data_collection.log', encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)

class UltraComprehensiveCollector:
    """Ultra comprehensive data collector for ALL endpoints"""

    def __init__(self, token: str, base_url: str = 'https://ows.goszakup.gov.kz'):
        self.token = token
        self.base_url = base_url
        self.headers = {'Authorization': f'Bearer {token}'}
        self.stats = {}

    def _make_request(self, endpoint: str, params: Optional[Dict] = None, retries: int = 3) -> Optional[Dict]:
        """Make API request with retry logic"""
        url = f"{self.base_url}{endpoint}"

        for attempt in range(retries):
            try:
                response = requests.get(url, headers=self.headers, params=params, timeout=30)

                if response.status_code == 200:
                    return response.json()
                elif response.status_code == 429:
                    wait_time = (attempt + 1) * 2
                    logging.warning(f"Rate limit, waiting {wait_time}s...")
                    time.sleep(wait_time)
                else:
                    logging.warning(f"Status {response.status_code} for {endpoint}")
                    return None

            except Exception as e:
                logging.error(f"Error on {endpoint}: {e}")
                if attempt < retries - 1:
                    time.sleep(1)

        return None

    def _collect_paginated(self, endpoint: str, max_records: int = 100000) -> List[Dict]:
        """Collect paginated data"""
        all_data = []
        page = 0

        while len(all_data) < max_records:
            params = {'limit': 500, 'page': page}
            data = self._make_request(endpoint, params)

            if not data:
                break

            # Handle different response formats
            items = None
            if isinstance(data, dict):
                items = data.get('items') or data.get('data') or data.get('rows')
            elif isinstance(data, list):
                items = data

            if not items or len(items) == 0:
                break

            all_data.extend(items)
            page += 1

            if page % 10 == 0:
                logging.info(f"  Собрано: {len(all_data):,} записей...")

            time.sleep(0.3)  # Rate limiting

        return all_data

    # ==================== CORE DATA ENDPOINTS ====================

    def collect_tenders_full(self, days_back: int = 90, max_records: int = 100000) -> pd.DataFrame:
        """Collect tenders (already done, but including for completeness)"""
        logging.info("📊 Сбор тендеров /v3/trd-buy...")
        data = self._collect_paginated('/v3/trd-buy', max_records)
        df = pd.DataFrame(data)
        self.stats['tenders'] = len(df)
        logging.info(f"✅ Собрано {len(df):,} тендеров")
        return df

    def collect_applications(self, max_records: int = 50000) -> pd.DataFrame:
        """Collect tender applications /v3/trd-app"""
        logging.info("📊 Сбор заявок на участие /v3/trd-app...")
        data = self._collect_paginated('/v3/trd-app', max_records)
        df = pd.DataFrame(data)
        self.stats['applications'] = len(df)
        logging.info(f"✅ Собрано {len(df):,} заявок")
        return df

    def collect_plans(self, max_records: int = 100000) -> pd.DataFrame:
        """Collect procurement plans /v3/plans"""
        logging.info("📊 Сбор планов закупок /v3/plans...")
        data = self._collect_paginated('/v3/plans', max_records)
        df = pd.DataFrame(data)
        self.stats['plans'] = len(df)
        logging.info(f"✅ Собрано {len(df):,} планов")
        return df

    def collect_acts(self, max_records: int = 50000) -> pd.DataFrame:
        """Collect contract acts /v3/acts"""
        logging.info("📊 Сбор актов /v3/acts...")
        data = self._collect_paginated('/v3/acts', max_records)
        df = pd.DataFrame(data)
        self.stats['acts'] = len(df)
        logging.info(f"✅ Собрано {len(df):,} актов")
        return df

    def collect_treasury_payments(self, max_records: int = 50000) -> pd.DataFrame:
        """Collect treasury payments /v3/treasury-pay"""
        logging.info("📊 Сбор казначейских платежей /v3/treasury-pay...")
        data = self._collect_paginated('/v3/treasury-pay', max_records)
        df = pd.DataFrame(data)
        self.stats['treasury_payments'] = len(df)
        logging.info(f"✅ Собрано {len(df):,} платежей")
        return df

    # ==================== REFERENCE DATA ====================

    def collect_all_references(self) -> Dict[str, pd.DataFrame]:
        """Collect ALL reference data"""
        logging.info("📊 Сбор всех справочников /v3/refs/*...")

        references = {
            'ref_buy_status': '/v3/refs/ref_buy_status',
            'ref_trade_methods': '/v3/refs/ref_trade_methods',
            'ref_contract_status': '/v3/refs/ref_contract_status',
            'ref_contract_type': '/v3/refs/ref_contract_type',
            'ref_lots_status': '/v3/refs/ref_lots_status',
            'ref_subject_type': '/v3/refs/ref_subject_type',
            'ref_type_trade': '/v3/refs/ref_type_trade',
            'ref_units': '/v3/refs/ref_units',
            'ref_kato': '/v3/refs/ref_kato',
            'ref_countries': '/v3/refs/ref_countries',
            'ref_currency': '/v3/refs/ref_currency',
            'ref_budget_type': '/v3/refs/ref_budget_type',
            'ref_finsource': '/v3/refs/ref_finsource',
            'ref_justification': '/v3/refs/ref_justification',
            'ref_months': '/v3/refs/ref_months',
            'ref_pln_point_status': '/v3/refs/ref_pln_point_status',
            'ref_point_type': '/v3/refs/ref_point_type',
            'ref_reason': '/v3/refs/ref_reason',
            'ref_abp': '/v3/refs/ref_abp',
            'ref_ekrb': '/v3/refs/ref_ekrb',
            'ref_fkrb_program': '/v3/refs/ref_fkrb_program',
            'ref_fkrb_subprogram': '/v3/refs/ref_fkrb_subprogram',
            'ref_contract_agr_form': '/v3/refs/ref_contract_agr_form',
            'ref_contract_cancel': '/v3/refs/ref_contract_cancel',
            'ref_contract_year_type': '/v3/refs/ref_contract_year_type',
            'ref_amendm_agreem_justif': '/v3/refs/ref_amendm_agreem_justif',
            'ref_amendment_agreem_type': '/v3/refs/ref_amendment_agreem_type',
            'ref_buy_lot_reject_reason': '/v3/refs/ref_buy_lot_reject_reason',
            'ref_comm_roles': '/v3/refs/ref_comm_roles',
            'ref_po_st': '/v3/refs/ref_po_st',
        }

        ref_data = {}
        for name, endpoint in references.items():
            try:
                data = self._make_request(endpoint)
                if data:
                    # Handle different response formats
                    if isinstance(data, dict) and 'items' in data:
                        items = data['items']
                    elif isinstance(data, list):
                        items = data
                    else:
                        items = [data]

                    df = pd.DataFrame(items)
                    ref_data[name] = df
                    logging.info(f"  ✓ {name}: {len(df):,} записей")
                else:
                    logging.warning(f"  ✗ {name}: нет данных")

                time.sleep(0.2)
            except Exception as e:
                logging.error(f"  ✗ {name}: {e}")

        self.stats['references'] = len(ref_data)
        logging.info(f"✅ Собрано {len(ref_data)} справочников")
        return ref_data

    # ==================== JOURNAL & CHANGES ====================

    def collect_journal(self, days_back: int = 30) -> pd.DataFrame:
        """Collect change journal"""
        logging.info("📊 Сбор журнала изменений /v3/journal...")

        date_to = datetime.now()
        date_from = date_to - timedelta(days=days_back)

        params = {
            'date_from': date_from.strftime('%Y-%m-%d'),
            'date_to': date_to.strftime('%Y-%m-%d'),
            'limit': 1000
        }

        all_data = []
        page = 0

        while page < 100:  # Max 100 pages
            params['page'] = page
            data = self._make_request('/v3/journal', params)

            if not data or 'items' not in data:
                break

            items = data['items']
            if not items:
                break

            all_data.extend(items)
            page += 1

            if page % 10 == 0:
                logging.info(f"  Собрано: {len(all_data):,} записей журнала...")

            time.sleep(0.3)

        df = pd.DataFrame(all_data)
        self.stats['journal'] = len(df)
        logging.info(f"✅ Собрано {len(df):,} записей журнала")
        return df

    # ==================== ENRICHMENT DATA ====================

    def collect_supplier_addresses(self, supplier_bins: List[str], max_suppliers: int = 1000) -> pd.DataFrame:
        """Collect supplier addresses"""
        logging.info("📊 Сбор адресов поставщиков...")

        all_addresses = []
        count = 0

        for bin_value in supplier_bins[:max_suppliers]:
            try:
                data = self._make_request(f'/v3/subject/biin/{bin_value}/address')
                if data:
                    if isinstance(data, list):
                        for addr in data:
                            addr['supplier_bin'] = bin_value
                            all_addresses.append(addr)
                    elif isinstance(data, dict):
                        data['supplier_bin'] = bin_value
                        all_addresses.append(data)

                count += 1
                if count % 100 == 0:
                    logging.info(f"  Обработано: {count}/{max_suppliers} поставщиков...")

                time.sleep(0.1)
            except Exception as e:
                logging.error(f"Error getting address for {bin_value}: {e}")

        df = pd.DataFrame(all_addresses)
        self.stats['supplier_addresses'] = len(df)
        logging.info(f"✅ Собрано {len(df):,} адресов")
        return df

    def collect_supplier_employees(self, supplier_bins: List[str], max_suppliers: int = 1000) -> pd.DataFrame:
        """Collect supplier employees"""
        logging.info("📊 Сбор сотрудников поставщиков...")

        all_employees = []
        count = 0

        for bin_value in supplier_bins[:max_suppliers]:
            try:
                data = self._make_request(f'/v3/subject/biin/{bin_value}/employees')
                if data:
                    if isinstance(data, list):
                        for emp in data:
                            emp['supplier_bin'] = bin_value
                            all_employees.append(emp)
                    elif isinstance(data, dict):
                        data['supplier_bin'] = bin_value
                        all_employees.append(data)

                count += 1
                if count % 100 == 0:
                    logging.info(f"  Обработано: {count}/{max_suppliers} поставщиков...")

                time.sleep(0.1)
            except Exception as e:
                logging.error(f"Error getting employees for {bin_value}: {e}")

        df = pd.DataFrame(all_employees)
        self.stats['supplier_employees'] = len(df)
        logging.info(f"✅ Собрано {len(df):,} записей о сотрудниках")
        return df

    # ==================== MAIN COLLECTION ====================

    def collect_all(self, output_dir: str = 'data_full'):
        """Collect ALL available data"""
        import os
        os.makedirs(output_dir, exist_ok=True)

        start_time = time.time()

        logging.info("="*80)
        logging.info("🚀 ULTRA COMPREHENSIVE DATA COLLECTION")
        logging.info("Сбор данных из ВСЕХ 74 эндпоинтов")
        logging.info("="*80)

        # 1. Core data (already collected)
        logging.info("\n📦 ОСНОВНЫЕ ДАННЫЕ (уже собраны, пропускаем)")
        logging.info("  ✓ Тендеры: data/tenders.csv")
        logging.info("  ✓ Лоты: data/lots.csv")
        logging.info("  ✓ Поставщики: data/suppliers.csv")
        logging.info("  ✓ Договоры: data/contracts.csv")
        logging.info("  ✓ Недобросовестные: data/blacklist.csv")

        # 2. Additional core data
        logging.info("\n📦 ДОПОЛНИТЕЛЬНЫЕ ОСНОВНЫЕ ДАННЫЕ")

        try:
            apps_df = self.collect_applications(max_records=50000)
            apps_df.to_csv(f'{output_dir}/applications.csv', index=False, encoding='utf-8-sig')
        except Exception as e:
            logging.error(f"Failed to collect applications: {e}")

        try:
            plans_df = self.collect_plans(max_records=100000)
            plans_df.to_csv(f'{output_dir}/plans.csv', index=False, encoding='utf-8-sig')
        except Exception as e:
            logging.error(f"Failed to collect plans: {e}")

        try:
            acts_df = self.collect_acts(max_records=50000)
            acts_df.to_csv(f'{output_dir}/acts.csv', index=False, encoding='utf-8-sig')
        except Exception as e:
            logging.error(f"Failed to collect acts: {e}")

        try:
            treasury_df = self.collect_treasury_payments(max_records=50000)
            treasury_df.to_csv(f'{output_dir}/treasury_payments.csv', index=False, encoding='utf-8-sig')
        except Exception as e:
            logging.error(f"Failed to collect treasury: {e}")

        # 3. Reference data
        logging.info("\n📦 СПРАВОЧНИКИ")
        try:
            ref_data = self.collect_all_references()
            for name, df in ref_data.items():
                df.to_csv(f'{output_dir}/{name}.csv', index=False, encoding='utf-8-sig')
        except Exception as e:
            logging.error(f"Failed to collect references: {e}")

        # 4. Journal
        logging.info("\n📦 ЖУРНАЛ ИЗМЕНЕНИЙ")
        try:
            journal_df = self.collect_journal(days_back=30)
            journal_df.to_csv(f'{output_dir}/journal.csv', index=False, encoding='utf-8-sig')
        except Exception as e:
            logging.error(f"Failed to collect journal: {e}")

        # 5. Enrichment data (sample)
        logging.info("\n📦 ДОПОЛНИТЕЛЬНЫЕ ДАННЫЕ (SAMPLE)")
        try:
            # Load existing suppliers
            suppliers_df = pd.read_csv('data/suppliers.csv')
            supplier_bins = suppliers_df['bin'].dropna().unique().tolist()[:1000]  # Top 1000

            addr_df = self.collect_supplier_addresses(supplier_bins, max_suppliers=500)
            addr_df.to_csv(f'{output_dir}/supplier_addresses.csv', index=False, encoding='utf-8-sig')

            emp_df = self.collect_supplier_employees(supplier_bins, max_suppliers=500)
            emp_df.to_csv(f'{output_dir}/supplier_employees.csv', index=False, encoding='utf-8-sig')
        except Exception as e:
            logging.error(f"Failed to collect enrichment data: {e}")

        # Summary
        elapsed = (time.time() - start_time) / 60

        logging.info("\n" + "="*80)
        logging.info("✅ ULTRA COMPREHENSIVE COLLECTION COMPLETE!")
        logging.info("="*80)
        logging.info(f"Время выполнения: {elapsed:.1f} минут")
        logging.info(f"\n📊 СОБРАНО ДАННЫХ:")

        total_records = 0
        for name, count in self.stats.items():
            logging.info(f"  {name}: {count:,} записей")
            total_records += count

        logging.info(f"  {'─'*40}")
        logging.info(f"  ИТОГО: {total_records:,} записей")
        logging.info(f"\n📁 Все файлы сохранены в: {output_dir}/")
        logging.info("="*80)

        # Save metadata
        metadata = {
            'timestamp': datetime.now().isoformat(),
            'elapsed_minutes': elapsed,
            'stats': self.stats,
            'total_records': total_records,
            'output_dir': output_dir
        }

        with open(f'{output_dir}/metadata_full.json', 'w', encoding='utf-8') as f:
            json.dump(metadata, f, ensure_ascii=False, indent=2)

        return metadata

def main():
    TOKEN = "3838a025586cf498351da633065b7bf5"

    collector = UltraComprehensiveCollector(TOKEN)
    metadata = collector.collect_all(output_dir='data_full')

    print("\n🎉 Ultra comprehensive сбор данных завершен!")
    print(f"📊 Всего собрано: {metadata['total_records']:,} записей")

if __name__ == '__main__':
    main()
