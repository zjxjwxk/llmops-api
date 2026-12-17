# LLMOps

An LLM application development and operation platform based on LangGraph and Flask.

## How to start

### Install Python Dependencies (recommend using Python 3.12):

1. Before installing the Python dependencies, we recommend you create a virtual environment:

    ```bash
    python -m venv venv
    ```

2. Activate the virtualenv

    ```bash
    source venv/bin/activate
    ```

3. Install Python packages with pip

    ```bash
    pip install -r requirements.txt
    ```

### Create Environment File `.env`

Create the environment file `.env` on the project root path referring to `.env.example`.

> 1. Change the database user and password in the `SQLALCHEMY_DATABASE_URI`.
> 2. Input the `OPENAI_API_KEY` and `OPENAI_BASE_URL`, which you can get from the OpenAI Platform (charging for tokens).

### Run Database

We use PostgreSQL as the database; you can choose other databases like MySQL as you need.
Run PostgreSQL via docker by the script `scripts/postgres-dev-docker-run.sh` (change the `POSTGRES_USER` and
`POSTGRES_PASSWORD` in the script as you need).

Before running the script, create the docker volume `postgres` used to persist the database data:

```bash
docker volume create postgres
```

Then run the script:

```bash
sh scripts/postgres-dev-docker-run.sh
```

### Run Redis

We use Redis as the cache. Run Redis via docker by the script `scripts/redis-docker-run.sh`:

```bash
sh scripts/redis-docker-run.sh
```

### Run Weaviate

We use Weaviate as the vector store. Run Weaviate via docker by the script `scripts/weaviate-docker-run.sh`.

Before running the script, create the docker volume `weaviate` used to persist the vector data:

```bash
docker volume create weaviate
```

Then run the script:

```bash
sh scripts/weaviate-docker-run.sh
```

### Run Object Store

We use OCI (Oracle Cloud Infrastructure) Object Storage Buckets as the object storage service, which has an always free tier. Create your
config and key file under the path `~/.oci` (see [How to Generate an API Signing Key](https://docs.oracle.com/en-us/iaas/Content/API/Concepts/apisigningkey.htm#two)).

### Create Database & Tables

The 'llmops' database is created **automatically** when the Flask app starts (or when any `flask db` command
runs): the app connects to the `postgres` maintenance database and creates 'llmops' if it does not exist.
Required PostgreSQL extensions (e.g. `uuid-ossp`) are also installed automatically (needs superuser privileges).

Then create tables with [Flask-Migrate](https://flask-migrate.readthedocs.io/en/latest/):

1. Init Flask DB:

    ```bash
    flask --app app.http.app db init
    ```

2. Create migration script:

    ```bash
    flask --app app.http.app db migrate -m "create_table"
    ```

3. Upgrade database (tables will be created):

    ```bash
    flask --app app.http.app db upgrade
    ```

### Run Celery

We use Celery as the distributed task queue to run time-consuming tasks asynchronously. Run Celery via:

```bash
celery -A app.http.app.celery worker --loglevel INFO --pool solo --concurrency 10
```

### Run Flask App

Run the Flask app with one command:

```bash
FLASK_APP=app/http/app.py FLASK_RUN_PORT=5001 python -m flask run
```

## How to Test

We use [pytest](https://docs.pytest.org/en/stable/) as our test framework.
You can configure the pytest configuration in the `pytest.ini` file.
The test codes are under the `test` folder.

Run test with `pytest`:

```bash
pytest
```
