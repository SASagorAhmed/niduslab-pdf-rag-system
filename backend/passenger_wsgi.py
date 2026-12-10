"""Passenger shim delegating to `wsgi_app.py`.

On CloudLinux cPanel Python Selector, configure:
  - Application startup file: `wsgi_app.py`
  - Application Entry point: `application`
cPanel then manages `passenger_wsgi.py` automatically without ever overwriting
`wsgi_app.py`.
"""

from wsgi_app import PassengerASGIAdapter, application  # noqa: F401
