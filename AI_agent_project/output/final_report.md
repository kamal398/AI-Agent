# E-Commerce Automation Pipeline — Final Report

## 1. Data Ingestion & Cleaning Summary
- **Vendor SKUs processed:** 25 (avg 13.6 non-empty bullets/SKU)
- **Raw sales lines:** 10,692
- **Valid recognized sales lines:** 10,182 (`Processed` + 447 `OJ Shipping` in-transit)
- **Excluded lines:** 452 `Cancelled`, 22 `Pending`, 36 zero-price/replacement lines
- **Carrier normalization:** 1,593 `Carrier Not Mapped` lines normalized to `Unmapped` (retained in revenue)

### Cleaning Notes
- Collapsed ragged Bullet 1-20 columns (avg 13.6 non-empty bullets/SKU) and stripped trailing punctuation in Material Used.
- Excluded 452 Cancelled lines (including all 94 zero-quantity lines) and 22 Pending lines from recognized sales.
- Excluded 36 active lines with price <= 0 or amount <= 0 (likely replacements/samples) from revenue totals.
- Included 447 'OJ Shipping' (in-transit) lines alongside 'Processed' lines.
- Normalized 1593 'Carrier Not Mapped' entries to 'Unmapped' without dropping their revenue.
- Stripped leading/trailing whitespace from Customer Name and SKU fields; identified 154 SKUs with 0 net units sold.

## 2. Sales Analysis (Jul–Sep 2025)
- **Date Range:** 2025-07-02 to 2025-09-01
- **Total Sales:** \$2,667,260.23
- **Units Sold:** 12,244
- **Valid Orders:** 9,915 (AOV: \$269.01)

### Top 10 Performing SKUs (by Revenue)
| Masked SKU | Revenue | Units | Orders | Avg Price | Supplier |
|---|---:|---:|---:|---:|---|
| MFK-46119 | \$52,085.34 | 185 | 173 | \$282.55 | Bluecrest Decor |
| IR150924 | \$38,515.53 | 30 | 30 | \$1,283.85 | Wexford Overseas |
| MFK-87865 | \$22,728.01 | 47 | 47 | \$483.57 | Larkspur Enterprises |
| MFK-107221 | \$20,676.36 | 56 | 56 | \$369.22 | Bluecrest Decor |
| MFK-363098 | \$18,439.80 | 91 | 90 | \$202.90 | Orbita Handicraft |
| MFK-62000 | \$18,164.32 | 57 | 55 | \$318.96 | Bluecrest Decor |
| MFK-991105 | \$16,988.13 | 55 | 55 | \$308.88 | Bluecrest Decor |
| MFK-394147 | \$14,308.84 | 39 | 35 | \$369.11 | Caldera Overseas |
| MFK-625892 | \$13,360.78 | 46 | 46 | \$290.45 | Bluecrest Decor |
| IR412953 | \$13,224.53 | 14 | 14 | \$944.61 | Palmero Wholesale |

### Low-Moving SKUs (Sample of 1-Unit SKUs)
| Masked SKU | Revenue | Units | Avg Price | Supplier |
|---|---:|---:|---:|---|
| IR151932 | \$3.77 | 1 | \$3.77 | Verano Creations |
| IR696598 | \$9.34 | 1 | \$9.34 | Highveld Enterprises |
| IR888836 | \$9.44 | 1 | \$9.44 | Tessora Enterprises |
| IR104020 | \$10.98 | 1 | \$10.98 | Juniper Furnishings |
| MFK-504705 | \$12.70 | 1 | \$12.70 | Palmero Interiors |
| IR628654 | \$13.18 | 1 | \$13.18 | Bluecrest Overseas |
| UQN-NH92292 | \$13.30 | 1 | \$13.30 | Ardenza Overseas |
| IR947743 | \$14.07 | 1 | \$14.07 | Tessora Enterprises |
| IR717168 | \$15.41 | 1 | \$15.41 | Tessora Enterprises |
| IR231425 | \$15.91 | 1 | \$15.91 | Highveld Designs |

### Non-Moving SKUs (0 Net Units Sold — Only Cancelled/Pending/\$0 Lines)
| Masked SKU | Excluded Order Count | Avg Quoted Price | Supplier |
|---|---:|---:|---|
| CIT-UR-6252-09 | 1 | \$342.40 | Zephyra Supply Co |
| DVF-122269 | 1 | \$525.11 | Granvia Decor |
| FDQ-78762 | 1 | \$1,233.97 | Orbita Overseas |
| IR102199 | 1 | \$21.18 | Brightloom Creations |
| IR112449 | 2 | \$294.94 | Tessora Trading Co |
| IR125809 | 2 | \$871.90 | Highveld Furnishings |
| IR151891 | 1 | \$88.89 | Ardenza Interiors |
| IR170708 | 1 | \$245.43 | Marloq Home |
| IR176331 | 1 | \$770.39 | Highveld Furnishings |
| IR177872 | 1 | \$636.38 | Highveld Furnishings |

### Business Insights
1. Revenue concentration in hero SKUs: The top 10 SKUs generated \$228,491.64 (8.6% of \$2,667,260.23 total sales), led by MFK-46119 (\$52,085.34 across 185 units).
2. Long-tail SKU sprawl: 1,686 SKUs sold only 1 unit over the 2-month period and 154 SKUs recorded 0 net units sold (only cancelled/pending/\$0 lines), indicating opportunities to rationalize slow-moving catalog items or bundle them with top sellers.
3. Fulfilment channel split: WareHouse fulfilment drives 65.8% of revenue (\$1,754,464.80) while Import accounts for 26.0% (\$693,191.23), showing strong reliance on stocked domestic inventory.
4. Carrier mapping gap: 1,534 valid order lines (8.4% of revenue, \$223,295.75) have 'Carrier Not Mapped', which limits freight-cost auditing and delivery SLA tracking across marketplace orders.
5. Customer concentration & order economics: Across 9,915 valid orders (12,244 units, AOV \$269.01), top account 'Delmore' contributes 21.7% of total revenue (\$579,767.93); meanwhile 452 cancelled lines represent lost demand worth investigating.

## 3. Product Content Generation
- Generated marketplace-ready titles, descriptions, 5 key features, and structured attributes for **25 / 25 SKUs**.
- Saved to `output/product_content.json` and `output/product_content.csv`.

## 4. Lifestyle Image Generation
- Generated **25 / 25** SKU-named lifestyle images in `output/images/{SKU}.png`.

## 5. Competitor Benchmarking
| SKU | Our Product | Competitor Product | Marketplace | Competitor Price | Our Price | Diff |
|---|---|---|---|---:|---:|---:|
| BM349936 | Benjara Power Reclining Chair w/ LED & USB (Black) | Latitude Run Faux Leather Power Recliner with USB & Cup Holders | Wayfair | \$549.99 | \$267.00 | -282.99 (-51.5%) |
| BM349938 | Benjara Oversized Corduroy Chaise Lounge (Dark Gray, Black) | Ivy Bronx Oversized Corduroy Chaise Lounge Chair with Throw Pillows | Wayfair | \$599.99 | \$576.39 | -23.60 (-3.9%) |
| BM349940 | Benjara 4-Drawer Tall Dresser Chest (White, Silver) | Saferich / Mainstays 4-Drawer Tall Bedroom Dresser Chest (32" W) | Walmart | \$219.99 | \$146.48 | -73.51 (-33.4%) |
| BM349944 | Benjara Round Mirror Glass LED Coffee Table (White, Gold) | Orren Ellis Round Fluted Mirrored Coffee Table with LED Lighting | Wayfair | \$479.99 | \$146.48 | -333.51 (-69.5%) |
| BM349946 | Benjara Faux Marble Coffee Table w/ Drawer (White, Black) | Walker Edison Modern Faux Marble Coffee Table with Storage Drawer | Amazon | \$249.99 | \$146.48 | -103.51 (-41.4%) |
| BM349951 | Benjara 70-Inch Electric Fireplace TV Stand (Gray Walnut, Gold) | Real Flame / Ameriwood Home 70" Electric Fireplace Media Console | Home Depot | \$649.00 | \$576.39 | -72.61 (-11.2%) |

### Competitive Insights
- **BM349936:** Priced \$282.99 (51.5%) below Wayfair; strong value positioning—highlight key features to capture margin. *(Derived from sales_data (7,500 valid FEDX/UPSN parcel-furniture tier lines, 75th-pct parcel / 45th-pct LTL unit price; SKU ship weight 129 lbs))*
- **BM349938:** Priced \$23.60 (3.9%) below Wayfair; strong value positioning—highlight key features to capture margin. *(Derived from sales_data (1,148 valid LTL heavy-furniture tier lines, median unit price; SKU ship weight 219 lbs))*
- **BM349940:** Priced \$73.51 (33.4%) below Walmart; strong value positioning—highlight key features to capture margin. *(Derived from sales_data (7,500 valid FEDX/UPSN parcel-furniture tier lines, median unit price; SKU ship weight 117 lbs))*
- **BM349944:** Priced \$333.51 (69.5%) below Wayfair; strong value positioning—highlight key features to capture margin. *(Derived from sales_data (7,500 valid FEDX/UPSN parcel-furniture tier lines, median unit price; SKU ship weight 115 lbs))*
- **BM349946:** Priced \$103.51 (41.4%) below Amazon; strong value positioning—highlight key features to capture margin. *(Derived from sales_data (7,500 valid FEDX/UPSN parcel-furniture tier lines, median unit price; SKU ship weight 84 lbs))*
- **BM349951:** Priced \$72.61 (11.2%) below Home Depot; strong value positioning—highlight key features to capture margin. *(Derived from sales_data (1,148 valid LTL heavy-furniture tier lines, median unit price; SKU ship weight 183 lbs))*
