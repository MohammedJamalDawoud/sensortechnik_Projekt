import argparse
import json
import os
from typing import Tuple, Optional, Sequence

import matplotlib.pyplot as plt
import numpy as np
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_squared_error
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import PolynomialFeatures

try:
    import pandas as pd  # optional, used when reading CSV/XLSX
except Exception:  # pragma: no cover
    pd = None


def load_data(
    xlsx_path: Optional[str],
    csv_path: Optional[str],
    x_col: Optional[str],
    y_col: Optional[str],
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Load calibration data from XLSX/CSV if provided, otherwise fall back to the embedded defaults.
    Returns (x_values, y_values) as numpy arrays with shape (n,).
    """
    if xlsx_path:
        if pd is None:
            raise RuntimeError("pandas is required to read Excel/CSV data but is not installed.")
        df = pd.read_excel(xlsx_path)
        if x_col is None or y_col is None:
            # take first two columns
            cols = list(df.columns[:2])
            if len(cols) < 2:
                raise ValueError("Excel file must contain at least two columns for X and Y.")
            x_col, y_col = cols[0], cols[1]
        return df[x_col].to_numpy(dtype=float), df[y_col].to_numpy(dtype=float)

    if csv_path:
        if pd is None:
            raise RuntimeError("pandas is required to read Excel/CSV data but is not installed.")
        df = pd.read_csv(csv_path)
        if x_col is None or y_col is None:
            cols = list(df.columns[:2])
            if len(cols) < 2:
                raise ValueError("CSV file must contain at least two columns for X and Y.")
            x_col, y_col = cols[0], cols[1]
        return df[x_col].to_numpy(dtype=float), df[y_col].to_numpy(dtype=float)

    # Fallback to embedded defaults
    bh1750_values = np.array(
        [
            2.5,
            3.33,
            10.38,
            17.5,
            26.67,
            33.33,
            39.17,
            46.67,
            50.83,
            60.0,
            65.83,
            74.17,
            85.0,
            90.83,
            97.5,
            104.17,
            110.0,
            118.3,
            171.33,
            198.33,
            239.17,
            270.83,
            305.83,
            340.0,
            441.67,
            486.67,
            442.5,
            430.0,
            450.0,
            488.0,
            525.0,
            567.0,
            599.0,
            625.0,
            659.0,
            697.0,
            728.0,
            758.0,
            789.0,
            827.0,
            858.0,
            895.0,
            927.5,
            963.0,
            1011.0,
            1128.0,
            1140.0,
            1310.0,
            1382.0,
        ]
    )
    spherical_values = np.array(
        [
            10,
            20,
            30,
            40,
            50,
            60,
            70,
            80,
            90,
            100,
            110,
            120,
            130,
            140,
            150,
            160,
            170,
            180,
            250,
            300,
            350,
            400,
            450,
            500,
            550,
            600,
            650,
            700,
            750,
            800,
            850,
            900,
            950,
            1000,
            1050,
            1100,
            1150,
            1200,
            1250,
            1300,
            1350,
            1400,
            1450,
            1500,
            1550,
            1600,
            1700,
            1800,
            1900,
        ]
    )
    return bh1750_values, spherical_values


def fit_and_report(
    x_values: Sequence[float],
    y_values: Sequence[float],
    max_degree: int,
    out_dir: str,
    report_path: str,
    model_out_path: Optional[str] = None,
) -> None:
    os.makedirs(out_dir, exist_ok=True)

    X = np.asarray(x_values, dtype=float).reshape(-1, 1)
    y = np.asarray(y_values, dtype=float)

    report_lines = ["LoRa Sensor Calibration Report", "====================================", ""]

    best_degree = 1
    best_mse = float("inf")
    best_model = None

    for degree in range(1, max_degree + 1):
        model = make_pipeline(PolynomialFeatures(degree), LinearRegression())
        model.fit(X, y)
        predicted_values = model.predict(X)

        mse = mean_squared_error(y, predicted_values)
        intercept = model.named_steps["linearregression"].intercept_
        coefficients = model.named_steps["linearregression"].coef_

        report_lines.append(f"Polynomial Degree: {degree}")
        report_lines.append(f"MSE: {mse:.4f}")
        report_lines.append(f"Intercept: {intercept:.4f}")
        report_lines.append(f"Coefficients: {', '.join(map(str, coefficients))}")
        report_lines.append("------------------------------------")

        if mse < best_mse:
            best_mse = mse
            best_degree = degree
            best_model = model

        # Plot and save
        plt.figure(figsize=(8, 6))
        plt.scatter(X[:, 0], y, label="Calibration Data", color="blue")
        plt.plot(X[:, 0], predicted_values, color="red", linestyle="dashed", label=f"Polynomial Degree {degree}")
        plt.xlabel("BH1750 Measured (Lux)")
        plt.ylabel("Corrected Lux (Spherical Illuminator)")
        plt.legend()
        plt.title(f"Calibration Curve - Polynomial Degree {degree}")
        svg_path = os.path.join(out_dir, f"calibration_degree_{degree}.svg")
        plt.savefig(svg_path, format="svg")
        plt.close()

    report_lines.append("")
    report_lines.append(f"Best Polynomial Degree: {best_degree} with MSE: {best_mse:.4f}")

    with open(report_path, "w", encoding="utf-8") as f:
        f.write("\n".join(report_lines) + "\n")

    if model_out_path and best_model is not None:
        lin = best_model.named_steps["linearregression"]
        poly = best_model.named_steps["polynomialfeatures"]
        model_data = {
            "degree": int(best_degree),
            "intercept": float(lin.intercept_),
            "coefficients": [float(c) for c in lin.coef_],
            "input_feature": "BH1750_lux",
            "target": "spherical_lux",
            "feature_names": list(poly.get_feature_names_out(["x"])),
        }
        with open(model_out_path, "w", encoding="utf-8") as f:
            json.dump(model_data, f, indent=2)

    print(f"Calibration report saved as {report_path}")
    print(f"SVG graphs saved in {out_dir}/")
    if model_out_path:
        print(f"Best model saved to {model_out_path}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fit polynomial calibration for BH1750 vs spherical illuminator.")
    parser.add_argument("--xlsx", type=str, default=None, help="Path to Excel file containing calibration data.")
    parser.add_argument("--csv", type=str, default=None, help="Path to CSV file containing calibration data.")
    parser.add_argument("--x-col", type=str, default=None, help="Column name for X values (BH1750 lux).")
    parser.add_argument("--y-col", type=str, default=None, help="Column name for Y values (spherical lux).")
    parser.add_argument("--degree-max", type=int, default=5, help="Maximum polynomial degree to evaluate.")
    parser.add_argument("--out-dir", type=str, default="model_graphs", help="Directory to store SVG outputs.")
    parser.add_argument("--report", type=str, default="calibration_report.txt", help="Path to save the text report.")
    parser.add_argument(
        "--model-json",
        type=str,
        default="calibration_best_model.json",
        help="Path to save the best model parameters (JSON). Set to empty to skip.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    x_values, y_values = load_data(args.xlsx, args.csv, args.x_col, args.y_col)
    model_json_path = args.model_json if args.model_json else None
    fit_and_report(x_values, y_values, args.degree_max, args.out_dir, args.report, model_json_path)
