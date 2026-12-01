
from setuptools import setup

setup(
    name='Flask-SQLAlchemy-Booster',
    version='0.7.0',
    description='A booster package for Flask and SQLAlchemy',
    long_description='Allows querying on Model classes, supports several common query operations, allows JSONification of models and relations and provides a simple query language for dynamically fetching data',
    packages=['flask_sqlalchemy_booster'],
    include_package_data=True,
    install_requires=[
        "toolspy>=0.3.1",
        "Flask>=3.0",
        "SQLAlchemy>=1.4,<2.0",
        "Flask-SQLAlchemy>=3.0,<3.1",
        "simplejson",
        "Schemalite>=0.2.1",
        "bleach",
        "future"
    ],
    tests_require=[
        "pytest"
    ],
    license='MIT',
    url='https://github.com/inkmonk/flask-sqlalchemy-booster',
    author='SuryaSankar',
    author_email='suryashankar.m@gmail.com')
