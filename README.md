Welcome to the project page for SNEx 3.0, an updated version of the [Supernova Exchange](https://supernova.exchange) built using the [TOM Toolkit](https://tomtoolkit.github.io/). To build your own TOM (Target Observation Manager), check out the [getting started guide](https://tomtoolkit.github.io/docs/getting_started).

The Supernova Exchange (3.0) is an interface for viewing and sharing observational
data of supernovae, and for requesting and managing observations
with the [LCO](https://lco.global/) network.

SNEx 3.0 is currently live at [supernova.exchange](https://supernova.exchange/). Most pages are private (proprietary data), but the "TNS Targets" page is public.

## For local development

Both options need [Docker](https://docs.docker.com/get-docker/) and start from an empty Postgres database. The only environment variable required for initial use is `SNEX2_SECRET_KEY`, which the steps below save in a `.env` file. Git ignores that file, so never commit it or put the key in `settings.py`. The key is only generated once. Others are needed for full functional testing and can go in the same file, see [Optional environment variables](#optional-environment-variables).

### Clone the repository

```bash
git clone https://github.com/LCOGT/snex2.git
cd snex2
```

### Docker

For the initial setup, create the secret key and run the `createsuperuser` management command to create an admin account to login to your SNEx
```bash
docker build -t lcogt/snex2:latest .
echo "export SNEX2_SECRET_KEY='$(docker run --rm --entrypoint python lcogt/snex2:latest -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())")'" >> .env
docker compose up -d
docker exec -it snex2-snex2-1 python manage.py createsuperuser
```
Open [http://localhost:8889](http://localhost:8889). The first start takes a minute or two while the database tables are created. `snex2-gw-listener` restarts repeatedly unless `SCIMMA_AUTH_USERNAME`, `SCIMMA_AUTH_PASSWORD` and `HOPSKOTCH_GROUP_ID` are set. To leave out the listener, use `docker compose up -d --build snex2`.

### Bare metal (database still uses docker)

Create and activate an environment with Python 3.11, using either venv:
```bash
python3.11 -m venv .venv
source .venv/bin/activate
```

or conda (for mamba, replace `conda` with `mamba`):
```bash
conda create -n snex2 python=3.11
conda activate snex2
```

Then install and set up SNEx. Our package management is through uv, so install uv into your environment first:
```bash
pip install uv
uv pip install -e ".[dev]"
echo "export SNEX2_SECRET_KEY='$(python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())")'" >> .env
source .env
docker compose up -d --wait snex2-db
python manage.py createcachetable
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py createsuperuser
python manage.py runserver 8889
```
Open [http://localhost:8889](http://localhost:8889).

### Optional environment variables

Add the ones you need to the `.env` file that has your secret key, one per line, with `export` and the value in single quotes:
```bash
export LCO_API_KEY='your-token'
```

| Variable | Used for | Format |
| --- | --- | --- |
| `SNEX2_DEBUG` | Debug mode with full error pages, bare metal only | `1`, or blank for off |
| `LCO_API_KEY` | Submitting and checking LCO observations. A real token submits real observations. | API token from your [LCO profile](https://observe.lco.global/accounts/profile) |
| `TNS_APIKEY`, `TNS_APIID` | TNS lookups | TNS bot API key and bot ID number |
| `TNS_BASE_URL` | TNS lookups | `https://www.wis-tns.org` or `https://sandbox.wis-tns.org` |
| `SCIMMA_AUTH_USERNAME`, `SCIMMA_AUTH_PASSWORD` | GW alerts | SCiMMA credential |
| `HOPSKOTCH_GROUP_ID` | GW alerts | Any name unique to you |
| `HERMES_BASE_URL` | Sharing to Hermes | `https://hermes.lco.global/`, with the trailing slash |
| `HERMES_API_KEY` | Sharing to Hermes | API token from your Hermes profile |
| `TM_TOKEN` | Reporting to Treasure Map | Treasure Map API token |
| `GW_PROPOSAL` | GW follow-up observations | LCO proposal ID, such as `KEY2020B-001` |
| `SAVE_TEST_ALERTS` | Saving test GW alerts | `true`, or blank for no |
| `SLACK_BOT_TOKEN` | Slack notifications | Slack bot token |
| `SNEX_EMAIL_PASSWORD` | Sending email from the SNEx account | Account app password |

To apply a change, run `docker compose up -d` again, or for bare metal run `source .env` and restart `runserver`.

### Default groups

A new database has no groups. To create the ones in `DEFAULT_GROUPS`, run this in `python manage.py shell` (in Docker, `docker exec -it snex2-snex2-1 python manage.py shell`):
```python
from django.conf import settings
from django.contrib.auth.models import Group
for name in settings.DEFAULT_GROUPS:
    Group.objects.get_or_create(name=name)
```

### Stop and pick up again later

```bash
docker compose down
```
This removes the containers but keeps the database, including after closing the terminal or restarting the computer. To start again, open Docker, then from the `snex2` directory:

- Fully dockerized:
  ```bash
  docker compose up -d
  ```

  After pulling new code, run `docker compose up -d --build`.

- Bare metal, after activating your environment (`source .venv/bin/activate` or `conda activate snex2`):
  ```bash
  source .env
  docker compose up -d --wait snex2-db
  python manage.py runserver 8889
  ```

  After pulling new code, run these before `runserver`:
  ```bash
  uv pip install -e ".[dev]"
  python manage.py migrate
  python manage.py collectstatic --noinput
  ```

  While `runserver` is running, Python and template changes show up on their own. Rerun `collectstatic` after changing CSS, JavaScript or images, and `migrate` after changing models.

### Start over from a fresh database

The `-v` permanently deletes the local database, including users and targets:
```bash
docker compose down -v
```

## License

This project is licensed under the terms of GPLv3. See the LICENSE file for more information.
