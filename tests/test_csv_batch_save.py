"""BatchSave with an uploaded CSV file, through the real EntitiesRouter.

In-memory SQLite and a tiny app, so no other database is needed.
"""
import io
import json

import pytest

from flask_sqlalchemy_booster import FlaskBooster, FlaskSQLAlchemyBooster
from flask_sqlalchemy_booster.entities_router import (
    BatchSave, EntitiesRouter, Entity)

db = FlaskSQLAlchemyBooster()


class Claim(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50))
    qty = db.Column(db.Integer)
    amount = db.Column(db.Numeric(10, 2))


def build_client(batch_save):
    app = FlaskBooster(__name__)
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite://'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    # a crash has to come back as a 500, like it does in production
    app.testing = False
    db.init_app(app)
    with app.app_context():
        db.create_all()
    EntitiesRouter(routes={
        'claims': Entity(model_class=Claim, batch_save=batch_save)
    }).mount_on(app)
    client = app.test_client()
    client.saved_claims = lambda: saved_claims(app)
    return client


def saved_claims(app):
    with app.app_context():
        return [
            (c.id, c.name, c.qty, None if c.amount is None else str(c.amount))
            for c in Claim.query.order_by(Claim.id).all()]


@pytest.fixture
def client():
    return build_client(BatchSave(unique_identifier_fields=['id']))


def upload(client, csv_bytes, **form):
    data = dict(form)
    data['file'] = (io.BytesIO(csv_bytes), 'upload.csv')
    return client.post(
        '/batch-save/claims', data=data, content_type='multipart/form-data')


def result_entries(response):
    return json.loads(response.get_data(as_text=True))['result']


def test_blank_cells_are_saved(client):
    response = upload(client, b"id,name,qty,amount\n,Pen,,\n,Ink,5,9.50\n")
    assert response.status_code == 200
    assert client.saved_claims() == [
        (1, 'Pen', None, None), (2, 'Ink', 5, '9.50')]


def test_blank_cell_keeps_the_existing_value(client):
    upload(client, b"id,name,qty\n,Pen,3\n")
    upload(client, b"id,name,qty\n1,,7\n")
    assert client.saved_claims() == [(1, 'Pen', 7, None)]


def test_short_row_keeps_the_existing_value(client):
    upload(client, b"id,name,qty\n,Pen,3\n")
    upload(client, b"id,name,qty\n1,Pencil\n")
    assert client.saved_claims() == [(1, 'Pencil', 3, None)]


def test_excel_bom_header_is_accepted(client):
    upload(client, b"id,name\n,Pen\n")
    response = upload(client, u"\ufeffid,name\n1,Pencil\n".encode('utf-8'))
    assert response.status_code == 200
    assert result_entries(response)[0]['status'] != 'failure'
    assert client.saved_claims() == [(1, 'Pencil', None, None)]


def test_rows_with_no_values_are_skipped(client):
    response = upload(client, b"id,name,qty\n,Pen,3\n,,\n,,\n")
    assert response.status_code == 200
    assert len(result_entries(response)) == 1
    assert client.saved_claims() == [(1, 'Pen', 3, None)]


def test_a_file_with_only_a_header_saves_nothing(client):
    response = upload(client, b"id,name,qty\n")
    assert response.status_code == 200
    assert result_entries(response) == []


@pytest.mark.parametrize('label,csv_bytes', [
    ('not utf-8', u"id,name\n,caf\xe9\n".encode('latin-1')),
    ('empty file', b""),
])
def test_unreadable_file_gets_a_400_and_saves_nothing(
        client, label, csv_bytes):
    response = upload(client, csv_bytes)
    assert response.status_code == 400, label
    body = json.loads(response.get_data(as_text=True))
    assert body['status'] == 'failure'
    assert body['error']
    assert client.saved_claims() == []


def test_a_cell_of_the_wrong_type_names_its_row_and_column(client):
    response = upload(client, b"id,name,qty\n,Pen,3\n,Ink,abc\n")
    assert response.status_code == 400
    error = json.loads(response.get_data(as_text=True))['error']
    assert 'row 3' in error.lower()
    assert 'qty' in error
    assert 'abc' in error
    assert client.saved_claims() == []


def test_a_bad_decimal_gets_a_readable_message(client):
    response = upload(client, b"id,amount\n,12x\n")
    assert response.status_code == 400
    error = json.loads(response.get_data(as_text=True))['error']
    assert 'amount' in error
    assert '12x' in error


def test_create_only_set_on_the_route_is_respected_for_uploads():
    client = build_client(BatchSave(
        unique_identifier_fields=['id'], create_only=True))
    upload(client, b"id,name\n,Pen\n")
    # any extra form field makes the route read its own form flags
    response = upload(client, b"id,name\n1,Pencil\n", note='x')
    assert result_entries(response)[0]['status'] == 'failure'
    assert client.saved_claims() == [(1, 'Pen', None, None)]


def test_update_only_set_on_the_route_is_respected_for_uploads():
    client = build_client(BatchSave(
        unique_identifier_fields=['id'], update_only=True))
    response = upload(client, b"id,name\n,Pen\n", note='x')
    assert result_entries(response)[0]['status'] == 'failure'
    assert client.saved_claims() == []


def test_json_batch_save_still_works(client):
    response = client.post(
        '/batch-save/claims',
        data=json.dumps([{'name': 'Pen', 'qty': 3}, {'name': 'Ink'}]),
        content_type='application/json')
    assert response.status_code == 200
    assert client.saved_claims() == [
        (1, 'Pen', 3, None), (2, 'Ink', None, None)]
