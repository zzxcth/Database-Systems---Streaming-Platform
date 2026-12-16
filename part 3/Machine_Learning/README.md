## 1. Development Environment

- Python 3.12
- Required packages are specified in `requirements.txt`.

Create and activate a virtual environment in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## 2. Supported Data Sources

The pipeline supports two input modes:

1. Part II Data Lake, which is the default and most reproducible option.
2. A live MySQL database containing the Part II relational schema.

Both modes produce the same model artifacts and output structure. The source datasets and database schema are never modified during training.

## 2.1 Data Lake Mode

The Part II source folder must contain:

```text
create_db.sql
streaming-data-lake/
```

From the `Machine_Learning` folder, run:

```powershell
python train.py --data-source lake --source "<PART_II_PROJECT_PATH>"
```

Optional parameters:

```powershell
python train.py --data-source lake --source "<PART_II_PROJECT_PATH>" --as-of 2026-11-23 --top-k 5
```

Default settings:

- Random seed: 2433
- Recommendation cutoff: November 23, 2026 at 00:00
- Recommendations per profile: 5

## 2.2 MySQL Database Mode

Database mode reads the same 23 Part II relational tables directly from MySQL. The database must contain the schema defined in `create_db.sql`.

The Part II SQL script defines the database name as:

Set the connection information in the same PowerShell window that will run the pipeline:

```powershell
$env:DB_HOST = ""
$env:DB_PORT = ""
$env:DB_NAME = ""
$env:DB_USER = ""
$env:DB_PASSWORD = ""
```

Each value must match the actual MySQL environment:

- `DB_HOST`: MySQL host name or IP address. Use `localhost` or `127.0.0.1` for a local server or a locally exposed Cloud SQL Proxy.
- `DB_PORT`: MySQL port.
- `DB_NAME`: Database name. 
- `DB_USER`: MySQL account name, not a profile email address.
- `DB_PASSWORD`: Password for the MySQL account.

The environment variables remain available only in the current PowerShell session unless the user configures them separately at the operating-system level.

After setting the connection variables, run:

```powershell
python train.py --data-source mysql
```

The database account requires `SELECT` permission on the 23 Part II tables. Training does not insert, update, or delete database records.

The optional `STREAMING_DB_URL` environment variable is also supported. When it is present, it takes precedence over the five individual database variables. Credentials should still be kept outside the submitted source files.
Training always creates `ML_RECOMMENDATION.csv` first. Writing recommendations to MySQL is a separate and explicit operation.

The following command validates the CSV against the live database but does not insert anything:

```powershell
python publish_recommendations.py --file ML_RECOMMENDATION.csv
```

After the dry run succeeds, insert the recommendations with:

```powershell
python publish_recommendations.py --file ML_RECOMMENDATION.csv --commit
```

The database account requires `INSERT` permission on `RECOMMENDATION` for this step. The insert uses parameterized statements inside a transaction. If validation or insertion fails, the transaction is not committed.

If another process has already used the generated `Rec_Id` range, request a new contiguous range during the transaction:

```powershell
python publish_recommendations.py --file ML_RECOMMENDATION.csv --commit --reassign-rec-ids
```

This option locks the current last recommendation row while determining the new ID range. It does not modify the database schema.


## 3. Independent Verification

Verify Data Lake outputs with:

```powershell
python verify_pipeline.py --data-source lake --source "<PART_II_PROJECT_PATH>"
```

Verify outputs against MySQL with:

```powershell
python verify_pipeline.py --data-source mysql
```