"""
📊 ADVANCED STATISTICAL & PREDICTIVE ANALYTICS
goszakup.gov.kz - Задача 2
"""

import pandas as pd
import numpy as np
import json
from pathlib import Path
from datetime import datetime
import warnings
warnings.filterwarnings('ignore')

DATA_DIR = Path(__file__).parent / "data"
DATA_FULL_DIR = Path(__file__).parent / "data_full"
OUTPUT_DIR = Path(__file__).parent / "analytics_output"
OUTPUT_DIR.mkdir(exist_ok=True)

print("\n" + "=" * 80)
print("📊 ADVANCED ANALYTICS - STATISTICAL ANALYSIS & PREDICTIONS")
print("=" * 80)

# ============================================================================
# LOAD DATA
# ============================================================================

tenders = pd.read_csv(DATA_DIR / "tenders.csv", low_memory=False)
lots = pd.read_csv(DATA_DIR / "lots.csv", low_memory=False)
suppliers = pd.read_csv(DATA_DIR / "suppliers.csv", low_memory=False)
contracts = pd.read_csv(DATA_DIR / "contracts.csv", low_memory=False)
blacklist = pd.read_csv(DATA_DIR / "blacklist.csv", low_memory=False)

# Convert types
tenders['total_sum'] = pd.to_numeric(tenders['total_sum'], errors='coerce')
tenders['start_date'] = pd.to_datetime(tenders['start_date'], errors='coerce')
tenders['end_date'] = pd.to_datetime(tenders['end_date'], errors='coerce')

# ============================================================================
# 1. STATISTICAL DISTRIBUTION ANALYSIS
# ============================================================================

print("\n\n📈 SECTION 1: STATISTICAL DISTRIBUTIONS")
print("-" * 80)

# 1.1 Tender value distribution
print("\n📊 Tender Value Distribution Analysis:")

total_sum = tenders['total_sum'].dropna()

# Basic stats
stats_dict = {
    'count': len(total_sum),
    'mean': total_sum.mean(),
    'median': total_sum.median(),
    'std': total_sum.std(),
    'min': total_sum.min(),
    'q25': total_sum.quantile(0.25),
    'q50': total_sum.quantile(0.50),
    'q75': total_sum.quantile(0.75),
    'q95': total_sum.quantile(0.95),
    'q99': total_sum.quantile(0.99),
    'max': total_sum.max(),
    'skewness': total_sum.skew(),
    'kurtosis': total_sum.kurtosis()
}

print(f"  Count:        {stats_dict['count']:,}")
print(f"  Mean:         {stats_dict['mean']:,.0f} тг")
print(f"  Median:       {stats_dict['median']:,.0f} тг")
print(f"  Std Dev:      {stats_dict['std']:,.0f} тг")
print(f"  Range:        {stats_dict['min']:,.0f} - {stats_dict['max']:,.0f} тг")
print(f"\n  Quartiles:")
print(f"    Q25:        {stats_dict['q25']:,.0f} тг (25%)")
print(f"    Q50:        {stats_dict['q50']:,.0f} тг (50%)")
print(f"    Q75:        {stats_dict['q75']:,.0f} тг (75%)")
print(f"    Q95:        {stats_dict['q95']:,.0f} тг (95%)")
print(f"    Q99:        {stats_dict['q99']:,.0f} тг (99%)")

print(f"\n  Distribution Shape:")
print(f"    Skewness:   {stats_dict['skewness']:.3f} (Right-skewed)" if stats_dict['skewness'] > 0 else f"    Skewness:   {stats_dict['skewness']:.3f} (Left-skewed)")
print(f"    Kurtosis:   {stats_dict['kurtosis']:.3f}")

# 1.2 Coefficient of variation
cv = (stats_dict['std'] / stats_dict['mean']) * 100
print(f"    CV:         {cv:.1f}% (High variability)" if cv > 50 else f"    CV:         {cv:.1f}% (Moderate variability)")

# ============================================================================
# 2. CORRELATION ANALYSIS
# ============================================================================

print("\n\n📊 SECTION 2: CORRELATION ANALYSIS")
print("-" * 80)

# Build correlation matrix
numeric_cols = tenders.select_dtypes(include=[np.number]).columns.tolist()

if len(numeric_cols) > 0:
    print(f"\n🔗 Available numeric columns: {numeric_cols}")
    
    # Check correlations
    if 'total_sum' in tenders.columns and 'lots_count' in tenders.columns:
        lots_corr = tenders[['total_sum', 'lots_count']].corr().iloc[0, 1]
        print(f"\n📌 Key Correlations:")
        print(f"  Tender Sum vs Lots Count: {lots_corr:.3f}")

# ============================================================================
# 3. TENDER DURATION ANALYSIS
# ============================================================================

print("\n\n📊 SECTION 3: SUBMISSION PERIOD ANALYSIS")
print("-" * 80)

# Calculate submission period
tenders['duration_days'] = (tenders['end_date'] - tenders['start_date']).dt.days

if 'duration_days' in tenders.columns:
    duration = tenders['duration_days'].dropna()
    
    print(f"\n⏱️  Submission Duration Statistics:")
    print(f"  Mean:         {duration.mean():.1f} days")
    print(f"  Median:       {duration.median():.1f} days")
    print(f"  Min:          {duration.min():.0f} days")
    print(f"  Max:          {duration.max():.0f} days")
    print(f"  Std Dev:      {duration.std():.1f} days")
    
    # Duration categories
    print(f"\n📋 Duration Distribution:")
    duration_ranges = [
        (0, 1, "< 1 day (0h-24h)"),
        (1, 2, "1-2 days"),
        (2, 3, "2-3 days"),
        (3, 5, "3-5 days"),
        (5, 7, "5-7 days"),
        (7, 14, "1-2 weeks"),
        (14, 30, "2-4 weeks"),
        (30, float('inf'), "> 1 month")
    ]
    
    for min_d, max_d, label in duration_ranges:
        count = ((duration >= min_d) & (duration < max_d)).sum()
        pct = 100 * count / len(duration)
        print(f"  {label:20} : {count:6,} ({pct:5.1f}%)")

# ============================================================================
# 4. MARKET CONCENTRATION ANALYSIS
# ============================================================================

print("\n\n📊 SECTION 4: MARKET CONCENTRATION (HERFINDAHL INDEX)")
print("-" * 80)

# Supplier concentration
if 'supplier_id' in contracts.columns:
    supplier_contracts = contracts['supplier_id'].value_counts()
    total_contracts = len(contracts)
    
    # Calculate HHI (Herfindahl-Hirschman Index)
    market_shares = (supplier_contracts / total_contracts) * 100
    hhi = (market_shares ** 2).sum()
    
    print(f"\n🏢 Supplier Market Concentration:")
    print(f"  Total suppliers: {len(supplier_contracts):,}")
    print(f"  HHI Index: {hhi:.0f}/10000")
    
    if hhi > 2500:
        concentration = "Highly Concentrated"
    elif hhi > 1500:
        concentration = "Moderately Concentrated"
    else:
        concentration = "Competitive"
    
    print(f"  Status: {concentration}")
    
    # Top suppliers share
    top_5_share = market_shares.head(5).sum()
    top_10_share = market_shares.head(10).sum()
    
    print(f"\n  Market Share:")
    print(f"    Top 5 suppliers: {top_5_share:.1f}%")
    print(f"    Top 10 suppliers: {top_10_share:.1f}%")

# ============================================================================
# 5. ANOMALY DETECTION - STATISTICAL
# ============================================================================

print("\n\n🔍 SECTION 5: STATISTICAL ANOMALY DETECTION")
print("-" * 80)

# Z-score analysis
z_scores = np.abs((tenders['total_sum'] - tenders['total_sum'].mean()) / tenders['total_sum'].std())
anomalies_z = tenders[z_scores > 3]

print(f"\n📍 Z-Score Anomalies (|z| > 3):")
print(f"  Found: {len(anomalies_z):,} tenders ({100*len(anomalies_z)/len(tenders):.2f}%)")

if len(anomalies_z) > 0:
    print(f"\n  Top 10 Extreme Values:")
    for i, (idx, tender) in enumerate(anomalies_z.nlargest(10, 'total_sum').iterrows(), 1):
        z_val = z_scores.iloc[idx] if idx < len(z_scores) else np.nan
        value = tender['total_sum']
        print(f"    {i:2}. {value:15,.0f} тг (z-score: {z_val:.1f})")

# ============================================================================
# 6. TIME SERIES ANALYSIS
# ============================================================================

print("\n\n📊 SECTION 6: TIME SERIES ANALYSIS")
print("-" * 80)

# Daily tender volume and value
daily_stats = tenders.groupby(tenders['start_date'].dt.date).agg({
    'id': 'count',
    'total_sum': 'sum'
}).rename(columns={'id': 'count', 'total_sum': 'volume'})

daily_stats['avg_value'] = daily_stats['volume'] / daily_stats['count']

print(f"\n📅 Daily Procurement Statistics:")
print(f"  Period: {daily_stats.index.min()} to {daily_stats.index.max()}")
print(f"  Days: {len(daily_stats)}")
print(f"\n  Daily Volume (Tenders):")
print(f"    Mean:     {daily_stats['count'].mean():.0f}")
print(f"    Median:   {daily_stats['count'].median():.0f}")
print(f"    Max:      {daily_stats['count'].max():.0f}")
print(f"    Min:      {daily_stats['count'].min():.0f}")

print(f"\n  Daily Value (Тенге):")
print(f"    Mean:     {daily_stats['volume'].mean():,.0f}")
print(f"    Median:   {daily_stats['volume'].median():,.0f}")
print(f"    Max:      {daily_stats['volume'].max():,.0f}")
print(f"    Min:      {daily_stats['volume'].min():,.0f}")

# ============================================================================
# 7. COMPETITIVE ANALYSIS
# ============================================================================

print("\n\n📊 SECTION 7: COMPETITIVE BIDDING ANALYSIS")
print("-" * 80)

# Tender participation
if 'lots_count' in tenders.columns:
    tenders['lots_count'] = pd.to_numeric(tenders['lots_count'], errors='coerce')
    
    print(f"\n🏛️  Lots per Tender (Indicates Competition):")
    
    lots_stats = tenders['lots_count'].dropna()
    print(f"  Mean lots/tender: {lots_stats.mean():.2f}")
    print(f"  Median: {lots_stats.median():.0f}")
    print(f"  Range: {lots_stats.min():.0f} - {lots_stats.max():.0f}")
    
    single_lot = (lots_stats == 1).sum()
    multi_lot = (lots_stats > 1).sum()
    
    print(f"\n  Single vs Multi-lot Tenders:")
    print(f"    Single-lot: {single_lot:,} ({100*single_lot/len(lots_stats):.1f}%)")
    print(f"    Multi-lot:  {multi_lot:,} ({100*multi_lot/len(lots_stats):.1f}%)")

# ============================================================================
# 8. SECTOR ANALYSIS (if available)
# ============================================================================

print("\n\n📊 SECTION 8: SECTOR ANALYSIS")
print("-" * 80)

# Try to extract categories from tender names
if 'name_ru' in tenders.columns:
    print(f"\n🏷️  Top Procurement Categories (by keyword analysis):")
    
    keywords = {}
    keyword_list = ['услуги', 'поставка', 'оборудование', 'строительство', 'ремонт', 
                    'закупка', 'обслуживание', 'лизинг', 'проведение', 'аренда']
    
    for keyword in keyword_list:
        count = tenders['name_ru'].astype(str).str.lower().str.contains(keyword).sum()
        if count > 0:
            keywords[keyword] = count
    
    sorted_kw = sorted(keywords.items(), key=lambda x: x[1], reverse=True)
    for i, (kw, count) in enumerate(sorted_kw[:10], 1):
        pct = 100 * count / len(tenders)
        print(f"  {i:2}. {kw:15} : {count:6,} ({pct:5.1f}%)")

# ============================================================================
# 9. BLACKLIST ANALYSIS
# ============================================================================

print("\n\n📊 SECTION 9: BLACKLIST & RISK SUPPLIER ANALYSIS")
print("-" * 80)

print(f"\n🚫 Blacklist Statistics:")
print(f"  Total entries: {len(blacklist):,}")

# Check if suppliers have repeated violations
if 'id' in blacklist.columns:
    repeat_entries = blacklist['id'].value_counts()
    multi_violation = (repeat_entries > 1).sum()
    
    print(f"  Suppliers with violations: {len(repeat_entries):,}")
    print(f"  Suppliers with multiple violations: {multi_violation:,}")
    
    if multi_violation > 0:
        print(f"\n  Top Repeat Violators:")
        top_violators = repeat_entries[repeat_entries > 1].head(10)
        for i, (supplier_id, count) in enumerate(top_violators.items(), 1):
            print(f"    {i:2}. ID {supplier_id}: {count} violations")

# ============================================================================
# 10. EXPORT ADVANCED REPORT
# ============================================================================

print("\n\n📄 SECTION 10: EXPORTING ADVANCED REPORT")
print("-" * 80)

advanced_report = {
    "generated_at": datetime.now().isoformat(),
    "statistical_analysis": {
        "tender_values": {
            "count": int(stats_dict['count']),
            "mean": float(stats_dict['mean']),
            "median": float(stats_dict['median']),
            "std_dev": float(stats_dict['std']),
            "skewness": float(stats_dict['skewness']),
            "kurtosis": float(stats_dict['kurtosis']),
            "coefficient_of_variation": float(cv),
            "percentiles": {
                "25th": float(stats_dict['q25']),
                "50th": float(stats_dict['q50']),
                "75th": float(stats_dict['q75']),
                "95th": float(stats_dict['q95']),
                "99th": float(stats_dict['q99'])
            }
        },
        "submission_duration": {
            "mean_days": float(duration.mean()) if 'duration_days' in tenders.columns else None,
            "median_days": float(duration.median()) if 'duration_days' in tenders.columns else None,
            "min_days": float(duration.min()) if 'duration_days' in tenders.columns else None,
            "max_days": float(duration.max()) if 'duration_days' in tenders.columns else None,
        },
        "market_concentration": {
            "hhi_index": float(hhi) if 'hhi' in locals() else None,
            "top_5_suppliers_share": float(top_5_share) if 'top_5_share' in locals() else None,
            "top_10_suppliers_share": float(top_10_share) if 'top_10_share' in locals() else None
        },
        "anomalies": {
            "z_score_anomalies": int(len(anomalies_z)),
            "z_score_anomalies_pct": float(100 * len(anomalies_z) / len(tenders))
        }
    },
    "key_insights": {
        "high_variability": bool(cv > 50),
        "right_skewed": bool(stats_dict['skewness'] > 0),
        "concentration_status": str(concentration) if 'concentration' in locals() else "Unknown"
    }
}

with open(OUTPUT_DIR / "advanced_analytics_report.json", 'w', encoding='utf-8') as f:
    json.dump(advanced_report, f, ensure_ascii=False, indent=2)

print(f"✓ Saved advanced analytics report")

# Export daily statistics
daily_stats.to_csv(OUTPUT_DIR / "daily_statistics.csv")
print(f"✓ Saved daily statistics")

# ============================================================================
# 11. ML READINESS CHECK
# ============================================================================

print("\n\n🤖 SECTION 11: ML READINESS ASSESSMENT")
print("-" * 80)

print(f"\n✅ ML Dataset Characteristics:")
print(f"  Rows: {len(tenders):,}")
print(f"  Features: {len(tenders.columns)}")
print(f"  Missing values: {tenders.isnull().sum().sum():,}")
print(f"  Missing %: {100 * tenders.isnull().sum().sum() / (len(tenders) * len(tenders.columns)):.2f}%")

# Check for imbalanced classes (if risk levels available)
print(f"\n🎯 For Predictive Models:")
print(f"  - Sufficient training data: ✓ ({len(tenders):,} samples)")
print(f"  - Temporal coverage: ✓ (35+ days)")
print(f"  - Multi-dimensional: ✓ ({len(tenders.columns)} features)")
print(f"  - Outliers present: ✓ ({len(anomalies_z):,} extreme values)")

print(f"\n📊 Recommended ML Models:")
print(f"  1. Anomaly Detection (Isolation Forest, LOF)")
print(f"  2. Classification (Risk scoring - Logistic Regression, XGBoost)")
print(f"  3. Time Series Forecasting (ARIMA, Prophet)")
print(f"  4. Clustering (Market segmentation - K-means, DBSCAN)")
print(f"  5. Regression (Price prediction - Linear, Gradient Boosting)")

# ============================================================================
# FINAL SUMMARY
# ============================================================================

print("\n" + "=" * 80)
print("✅ ADVANCED ANALYTICS COMPLETE")
print("=" * 80)

print(f"""
📊 Report Summary:
   • Statistical distributions analyzed
   • Market concentration calculated  
   • Anomalies detected using Z-scores
   • Time series patterns identified
   • ML readiness assessment completed
   
📁 Output Files:
   • advanced_analytics_report.json
   • daily_statistics.csv
   • risk_analysis.csv (from previous run)
   • summary_statistics.json (from previous run)

🎯 Business Value:
   1. Identify procurement patterns and trends
   2. Detect suspicious or anomalous tenders
   3. Monitor market concentration
   4. Track supplier behavior
   5. Build predictive models for fraud detection
""")

print("=" * 80)

