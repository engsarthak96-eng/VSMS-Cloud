"""Lightweight ML analytics for workshop demand.
Uses historical daily appointment counts to estimate the next-day demand.
"""
def build_analytics(data):
    rows = list(data.get("daily", []))
    if len(rows) < 2:
        return {"model":"Linear Regression","prediction":None,"insight":"Add more appointment records to train the demand model."}
    try:
        from sklearn.linear_model import LinearRegression
        x=[[i] for i in range(len(rows))]
        y=[int(r["count"]) for r in rows]
        model=LinearRegression().fit(x,y)
        prediction=max(0, round(float(model.predict([[len(rows)]])[0]),2))
        trend="increasing" if model.coef_[0]>0.05 else "decreasing" if model.coef_[0]<-0.05 else "stable"
        return {"model":"Linear Regression","prediction":prediction,"trend":trend,"insight":f"Historical appointment demand is {trend}. Estimated next-day bookings: {prediction}."}
    except Exception as exc:
        return {"model":"Linear Regression","prediction":None,"insight":f"ML analysis unavailable: {exc}"}
