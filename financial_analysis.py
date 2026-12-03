from sqlalchemy import text
from Database import engine

query = text("""
    SELECT
        b.id,
        b.business_name,
        fr.financial_year,
        fr.revenue,
        fr.expenses,
        fr.total_assets,
        fr.total_liabilities,
        fr.net_profit,
        fr.operating_cash_flow
    FROM businesses b
    JOIN financial_records fr
        ON b.id = fr.business_id
    ORDER BY b.id;
""")

with engine.connect() as connection:
    result = connection.execute(query)

    for row in result.mappings():

        print("\nCompany found:", row["business_name"])

        revenue = float(row["revenue"])
        net_profit = float(row["net_profit"])

        if revenue > 0:
            profit_margin = (net_profit / revenue) * 100
        else:
            profit_margin = 0

        total_assets = float(row["total_assets"])
        total_liabilities = float(row["total_liabilities"])

        if total_assets > 0:
            debt_ratio = (total_liabilities / total_assets) * 100
        else:
            debt_ratio = 0

        print("Net Profit Margin:", round(profit_margin, 2), "%")
        print("Debt-to-Asset Ratio:", round(debt_ratio, 2), "%")
        print("--------------------------------")