# =============================================================================
# Procurement Analytics Case Study
# Deliverable 1 - Working File
#
# Objective:
# Evaluate whether Spot purchases were actually good deals after considering:
# - Purchase price
# - Transport cost
# - Storage cost
# - Shelf-life consumption
# - Storage capacity constraints
#
# Source Files:
# - purchase_metadata_SAMPLE.xlsx
# - material_classification_SAMPLE.csv
# - material_price_benchmark_SAMPLE.csv
# - center_storage_capacity_SAMPLE.csv
#
# =============================================================================

import pandas as pd
import numpy as np

# =============================================================================
# DATA LOCATION
# =============================================================================

DATA_PATH = r"C:\Users\USUARIO\Downloads\development\\"

# =============================================================================
# 1. LOAD SOURCE FILES
#
# purchase_metadata:
# Transactional purchase order information.
#
# classification:
# Material hierarchy, shelf life and storage cost parameters.
#
# benchmark:
# Historical and planned market reference prices.
#
# capacity:
# Maximum storage capacity per center.
# =============================================================================

purchase = pd.read_excel(
    DATA_PATH + "purchase_metadata_SAMPLE.xlsx"
)

classification = pd.read_csv(
    DATA_PATH + "material_classification_SAMPLE.csv"
)

benchmark = pd.read_csv(
    DATA_PATH + "material_price_benchmark_SAMPLE.csv"
)

capacity = pd.read_csv(
    DATA_PATH + "center_storage_capacity_SAMPLE.csv"
)


print("Files loaded successfully.")

# =============================================================================
# 2. BASIC DATA QUALITY ASSESSMENT
#
# Review missing values and duplicate purchase orders before starting
# the integration process.
# =============================================================================

print("\n==============================")
print("MISSING VALUES")
print("==============================")
print(purchase.isnull().sum())

print("\n==============================")
print("DUPLICATED PURCHASE ORDERS")
print("==============================")
print(purchase["POSampleID"].duplicated().sum())

# =============================================================================
# 3. MATERIAL CODE STANDARDIZATION
#
# During exploratory analysis, some records may use inconsistent
# material identifiers.
#
# Example:
# MAT-01004 -> MAT-1004
# MAT-01015 -> MAT-1015
#
# Standardization prevents incorrect joins with classification
# and benchmark datasets.
# =============================================================================

purchase["MaterialCode"] = (
    purchase["MaterialCode"]
    .astype(str)
    .str.strip()
)

purchase["MaterialCode"] = (
    purchase["MaterialCode"]
    .replace(
        {
            "MAT-01004": "MAT-1004",
            "MAT-01015": "MAT-1015"
        }
    )
)

# =============================================================================
# 4. DATE CONVERSION
#
# Convert textual date fields into datetime format for future
# validations and temporal analysis.
# =============================================================================

purchase["OrderDate"] = pd.to_datetime(
    purchase["OrderDate"],
    errors="coerce"
)

benchmark["PreviousPriceDate"] = pd.to_datetime(
    benchmark["PreviousPriceDate"],
    errors="coerce"
)

benchmark["PlannedPriceDate2"] = pd.to_datetime(
    benchmark["PlannedPriceDate2"],
    errors="coerce"
)

benchmark["PlannedPriceDate3"] = pd.to_datetime(
    benchmark["PlannedPriceDate3"],
    errors="coerce"
)

# =============================================================================
# 5. BUILD REFERENCE PRICE
#
# The benchmark file contains:
# - Previous market price
# - Planned market price 2
# - Planned market price 3
#
# We estimate a single comparison benchmark using the average
# of the available reference prices.
# =============================================================================

benchmark["ReferencePriceUSD"] = benchmark[
    [
        "PreviousPriceUSD",
        "PlannedPrice2USD",
        "PlannedPrice3USD"
    ]
].mean(axis=1)

# =============================================================================
# 6. DATA INTEGRATION
#
# Combine purchase transactions with:
# - Material information
# - Price benchmarks
# - Storage capacity information
#
# Main Business Keys:
# MaterialCode
# Center
# =============================================================================

df = (
    purchase
    .merge(
        classification,
        on="MaterialCode",
        how="left"
    )
    .merge(
        benchmark[
            [
                "MaterialCode",
                "Center",
                "ReferencePriceUSD"
            ]
        ],
        on=[
            "MaterialCode",
            "Center"
        ],
        how="left"
    )
    .merge(
        capacity,
        on="Center",
        how="left"
    )
)

print("\nIntegrated dataset created successfully.")

# =============================================================================
# 7. STORAGE COST
#
# Inventory generates additional cost while sitting in storage.
#
# Formula:
# Quantity × Daily Storage Cost × Days In Storage
#
# Missing storage parameters are treated as zero in the base scenario.
# =============================================================================

df["StorageCost"] = (
    df["OrderQuantity"]
    * df["StorageCostPerUnitPerDay"].fillna(0)
    * df["DaysInStorage"].fillna(0)
)

# =============================================================================
# 8. PURCHASE COST
#
# Direct purchasing expenditure before logistics and storage costs.
# =============================================================================

df["PurchaseCost"] = (
    df["OrderQuantity"]
    * df["UnitPriceUSD"]
)

# =============================================================================
# 9. TOTAL COST
#
# Represents the realized cost of the purchase after incorporating:
# - Material acquisition
# - Transportation
# - Inventory holding cost
# =============================================================================

df["TotalCost"] = (
    df["PurchaseCost"]
    + df["TransportCostUSD"].fillna(0)
    + df["StorageCost"]
)

# =============================================================================
# 10. EFFECTIVE UNIT COST
#
# Real cost per unit after considering all available cost
# components in the dataset.
# =============================================================================

df["EffectiveUnitCost"] = (
    df["TotalCost"]
    / df["OrderQuantity"]
)

# =============================================================================
# 11. GROSS SAVINGS
#
# Compare the actual paid price against the benchmark reference.
#
# Positive value:
# Purchased below benchmark.
#
# Negative value:
# Purchased above benchmark.
# =============================================================================

df["GrossSavingUSD"] = (
    (
        df["ReferencePriceUSD"]
        - df["UnitPriceUSD"]
    )
    * df["OrderQuantity"]
)

# =============================================================================
# 12. NET BENEFIT
#
# Core metric of the analysis.
#
# A purchase should not be evaluated solely by its purchase price.
#
# Net Benefit =
# Gross Savings
# - Transport Cost
# - Storage Cost
#
# Positive values indicate that benchmark savings exceeded
# additional operational costs.
# =============================================================================

df["NetBenefitUSD"] = (
    df["GrossSavingUSD"].fillna(0)
    - df["TransportCostUSD"].fillna(0)
    - df["StorageCost"].fillna(0)
)

# =============================================================================
# 13. SHELF-LIFE UTILIZATION
#
# Measures what percentage of the material's available shelf life
# was consumed while remaining in storage.
#
# Examples:
#
# 0.25 = 25% consumed
# 0.75 = 75% consumed
# 1.00 = 100% consumed
# 1.50 = storage time exceeded shelf life
# =============================================================================

df["ShelfLifeUsage"] = np.where(
    df["ShelfLifeDays"].notna(),
    (
        df["DaysInStorage"]
        /
        df["ShelfLifeDays"]
    ),
    np.nan
)

# =============================================================================
# 14. SHELF-LIFE RISK CLASSIFICATION
#
# Healthy:
# Less than 50% of useful life consumed.
#
# Risk Zone:
# Between 50% and 100%.
#
# Exceeded:
# More storage days than available shelf life.
# =============================================================================

def classify_life(value):

    if pd.isna(value):
        return "No Shelf Life"

    if value < 0.50:
        return "Healthy"

    if value < 1.00:
        return "Risk Zone"

    return "Exceeded"


df["ShelfLifeStatus"] = (
    df["ShelfLifeUsage"]
    .apply(classify_life)
)

# =============================================================================
# 15. STORAGE CAPACITY ANALYSIS
#
# Since exact warehouse occupancy over time is unavailable,
# the analysis compares order quantity against total center capacity.
#
# Orders larger than the center capacity are flagged for review.
# =============================================================================

df["CapacityUtilization"] = (
    df["OrderQuantity"]
    /
    df["StorageCapacityUnits"]
)

df["CapacityExceeded"] = (
    df["OrderQuantity"]
    >
    df["StorageCapacityUnits"]
)

# =============================================================================
# 16. DEAL CLASSIFICATION
#
# Simple business interpretation of purchase outcome.
# =============================================================================

df["GoodDeal"] = np.where(
    df["NetBenefitUSD"] > 0,
    "Yes",
    "No"
)

# =============================================================================
# 17. SUMMARY BY BUYING MODE
#
# Compare Spot versus Contract purchases.
# =============================================================================

summary_buying_mode = (
    df
    .groupby("BuyingMode")
    .agg(
        Orders=(
            "POSampleID",
            "count"
        ),
        AvgNetBenefitUSD=(
            "NetBenefitUSD",
            "mean"
        ),
        AvgEffectiveUnitCost=(
            "EffectiveUnitCost",
            "mean"
        ),
        GoodDealsPct=(
            "GoodDeal",
            lambda x:
            round(
                (x == "Yes").mean() * 100,
                2
            )
        )
    )
    .reset_index()
)

# =============================================================================
# 18. SUMMARY BY CATEGORY
#
# Determine whether purchase performance changes according to
# the type of material being acquired.
# =============================================================================

summary_category = (
    df
    .groupby(
        [
            "BuyingMode",
            "Category"
        ]
    )
    .agg(
        Orders=(
            "POSampleID",
            "count"
        ),
        AvgNetBenefitUSD=(
            "NetBenefitUSD",
            "mean"
        ),
        AvgEffectiveUnitCost=(
            "EffectiveUnitCost",
            "mean"
        )
    )
    .reset_index()
)

# =============================================================================
# 19. SHELF-LIFE ANALYSIS
#
# Evaluate whether shelf-life exposure is associated with
# deteriorating economic performance.
# =============================================================================

shelf_life_analysis = (
    df
    .groupby(
        "ShelfLifeStatus"
    )
    .agg(
        Orders=(
            "POSampleID",
            "count"
        ),
        AvgNetBenefitUSD=(
            "NetBenefitUSD",
            "mean"
        )
    )
    .reset_index()
)

# =============================================================================
# 20. SUSPICIOUS ORDERS
#
# Business-risk review:
# - Capacity exceeded
# - Shelf life exceeded
#
# These orders deserve additional investigation.
# =============================================================================

suspicious_orders = df[
    (
        df["CapacityExceeded"]
    )
    |
    (
        df["ShelfLifeStatus"]
        == "Exceeded"
    )
]

# =============================================================================
# 21. EXPORT ANALYTICAL OUTPUTS
#
# Export all relevant datasets used to support conclusions
# and future reporting.
# =============================================================================

df.to_csv(
    "integrated_dataset.csv",
    index=False
)

summary_buying_mode.to_csv(
    "purchase_summary_by_mode.csv",
    index=False
)

summary_category.to_csv(
    "purchase_summary_by_category.csv",
    index=False
)

shelf_life_analysis.to_csv(
    "shelf_life_analysis.csv",
    index=False
)

suspicious_orders.to_csv(
    "suspicious_orders.csv",
    index=False
)

# =============================================================================
# 22. FINAL OUTPUT REVIEW
# =============================================================================

print("\n==============================")
print("SUMMARY BY BUYING MODE")
print("==============================")
print(summary_buying_mode)

print("\n==============================")
print("SUMMARY BY CATEGORY")
print("==============================")
print(summary_category)

print("\n==============================")
print("SHELF-LIFE ANALYSIS")
print("==============================")
print(shelf_life_analysis)

print("\n==============================")
print("SUSPICIOUS ORDERS")
print("==============================")
print(len(suspicious_orders))

print("\nAnalysis completed successfully.")