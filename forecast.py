def forecast_next(monthly_totals):
    """Predict the next month's total from a list of past monthly totals.

    Uses a simple straight-line fit (least squares). With fewer than
    2 values it returns the last value (or 0 if the list is empty).
    """
    values = [float(v) for v in monthly_totals]
    n = len(values)
    if n == 0:
        return 0.0
    if n == 1:
        return round(values[0], 2)

    xs = range(n)
    mean_x = sum(xs) / n
    mean_y = sum(values) / n
    denom = sum((x - mean_x) ** 2 for x in xs)
    slope = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, values)) / denom
    intercept = mean_y - slope * mean_x

    prediction = intercept + slope * n
    return round(max(prediction, 0.0), 2)