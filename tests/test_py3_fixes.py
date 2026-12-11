from flask_sqlalchemy_booster.json_encoder import json_encoder
from flask_sqlalchemy_booster.utils import (
    nullify_empty_values_in_dict, remove_empty_values_in_dict)


def test_remove_empty_values_with_blank_cells():
    row = {'a': '', 'b': 'x', 'c': '', 'd': 0}
    assert remove_empty_values_in_dict(row) == {'b': 'x', 'd': 0}


def test_nullify_empty_values_with_blank_cells():
    row = {'a': '', 'b': 'x'}
    assert nullify_empty_values_in_dict(row) == {'a': None, 'b': 'x'}


class RaisesOnAttribute(object):
    def __getattr__(self, name):
        raise RuntimeError('no attribute access')


def test_json_encoder_survives_objects_that_raise_on_attribute_access():
    assert json_encoder(RaisesOnAttribute()) is not None


def test_json_encoder_uses_todict():
    class WithTodict(object):
        def todict(self):
            return {'k': 1}
    assert json_encoder(WithTodict()) == {'k': 1}


def test_permit_only_allowed_fields_drops_disallowed_keys():
    from flask_sqlalchemy_booster.entities_router.crud_constructors import (
        permit_only_allowed_fields)
    data = {'name': 'a', 'is_admin': True, 'x': 1}
    permit_only_allowed_fields(data, fields_allowed_to_be_set=['name'])
    assert data == {'name': 'a'}


class _FakeQuery(object):
    def __init__(self, total):
        self.total, self.start, self.size = total, 0, None

    def count(self):
        return max(self.total - self.start, 0)

    def offset(self, n):
        self.start = n
        return self

    def limit(self, n):
        self.size = n
        return self

    def all(self):
        return list(range(self.start, min(self.start + self.size, self.total)))


def test_buckets_with_offsets_covers_every_item():
    from flask_sqlalchemy_booster.query_booster import QueryBooster
    q = _FakeQuery(25)
    got = [i for b in QueryBooster.buckets(q, bucket_size=10) for i in b]
    assert got == list(range(25))


def test_batch_save_uses_application_csv_reader(tmp_path):
    import inspect
    from flask_sqlalchemy_booster.entities_router import BatchSave
    from flask_sqlalchemy_booster.entities_router.crud_constructors import (
        construct_batch_save_view_function)
    reader = lambda path, model_class: []
    assert BatchSave(csv_rows_reader=reader).csv_rows_reader is reader
    assert BatchSave().csv_rows_reader is None
    assert 'csv_rows_reader' in inspect.signature(
        construct_batch_save_view_function).parameters
