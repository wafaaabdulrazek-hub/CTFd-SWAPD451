Installation
============

Requirements
------------

* Python 3.11
* uv (Python package manager)

Run CTFd
--------

.. code-block:: bash

   uv sync --python 3.11
   .venv/bin/python serve.py

Then open http://localhost:4000 in the browser and follow the setup page to create the admin account.

Run the tests
-------------

.. code-block:: bash

   pytest -n auto -p no:randomly --cov=CTFd --cov-report=term-missing
