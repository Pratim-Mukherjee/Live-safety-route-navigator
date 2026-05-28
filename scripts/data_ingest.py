"""Data ingestion helper for India Safety Navigator."""

import pandas as pd


def load_raw_accident_data(path):
    return pd.read_csv(path)


def main():
    print('This script is a placeholder for raw data ingestion and processing steps.')


if __name__ == '__main__':
    main()
