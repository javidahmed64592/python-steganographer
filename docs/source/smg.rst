Software Maintenance Guide
===========================

How to set up a development environment for |project_name|, and how to test and release changes.

It has a Python backend, built on `python-template-server <https://github.com/javidahmed64592/python-template-server>`_, and a Next.js frontend.
The frontend is exported as static files, which the backend serves together with its API.

Requirements
------------

- `uv <https://docs.astral.sh/uv/>`_, which also installs the right version of Python
- `Node.js <https://nodejs.org/>`_ 25, the version that CI uses
- `Docker <https://docs.docker.com/get-docker/>`_ with the Compose plugin, only needed to run the container

Running
-------

Create the settings and install the dependencies:

.. code-block:: sh

   cp .env.example .env
   uv sync --all-extras

Leave ``NGINX_PROXY_URL`` empty in ``.env``. With an address there, the page shows a log out button, which only works behind rocket-auth-server.

Start the backend, with its API at ``http://localhost:8000/api``:

.. code-block:: sh

   uv run |repo_name|

Then start the frontend in another terminal:

.. code-block:: sh

   cd |repo_name|-frontend
   npm ci
   npm run dev

Open ``http://localhost:3000``. Changes to the frontend appear straight away, and requests for ``/api`` are sent to the address in ``.env``.
Restart the backend to see changes to it.

Running in Docker
~~~~~~~~~~~~~~~~~

This builds the frontend and the backend as they're released, and doesn't need nginx. The site is only published on this computer, at ``http://localhost:8000``:

.. code-block:: sh

   export COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml
   docker compose up --build -d
   docker compose logs -f |repo_name|
   docker compose down

Testing, Linting and Type Checking
----------------------------------

CI runs these on every pull request. For the backend:

.. code-block:: sh

   # Run tests with coverage
   uv run -m pytest

   # Lint, format and check types
   uv run -m ruff check .
   uv run -m ruff format .
   uv run -m ty check .

   # Look for security problems in the code and its dependencies
   uv run bandit -r |package_name|/
   uv run pip-audit

   # Check the project file, and that its versions match the lock file
   uv run validate-pyproject pyproject.toml
   uv run uv-align --check

For the frontend, from its folder:

.. code-block:: sh

   # Run tests with coverage
   npm run test:coverage

   # Lint, check formatting and check types
   npm run quality

   # The same, but fix what can be fixed
   npm run quality:fix

   # Look for security problems in the dependencies
   npm audit

Updating Shared Code
--------------------

- **Backend:** configuration, middleware, rate limiting and logging are in python-template-server. Change them there, then run ``uv lock --upgrade-package python-template-server`` here.
- **Frontend:** the theme, navigation, footer and health indicator are copies that are the same in every Next.js site. ``CLAUDE.md`` lists the files. What differs between the sites is in ``src/lib/site.ts``.

Building the Documentation
--------------------------

.. code-block:: sh

   uv run sphinx-build -M html docs/source/ docs/build/

Open ``docs/build/html/index.html``. Merging to ``main`` publishes it to GitHub Pages.

Releasing
---------

1. Change the version in ``pyproject.toml`` and in the frontend's ``package.json``.
2. Run ``uv lock``, and ``npm install`` in the frontend's folder, to change it in both lock files.
3. Merge to ``main``. That creates a release on GitHub and publishes the Docker image.
