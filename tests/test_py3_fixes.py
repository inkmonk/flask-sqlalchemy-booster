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
