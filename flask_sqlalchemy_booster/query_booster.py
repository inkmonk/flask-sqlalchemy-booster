from __future__ import absolute_import
from math import ceil
from flask import abort, has_request_context, request
from flask_sqlalchemy.query import Query as BaseQuery
from flask_sqlalchemy.pagination import Pagination
from six.moves import range


def _page_args(page, per_page, error_out, max_per_page):
    """The paging rules the API has always answered with (Flask-SQLAlchemy 2.5).

    Flask-SQLAlchemy 3 differs in one case: per_page=0 is a 404 there, while
    here it is an empty page (and pages == 0).
    """
    if has_request_context():
        if page is None:
            try:
                page = int(request.args.get('page', 1))
            except (TypeError, ValueError):
                if error_out:
                    abort(404)
                page = 1
        if per_page is None:
            try:
                per_page = int(request.args.get('per_page', 20))
            except (TypeError, ValueError):
                if error_out:
                    abort(404)
                per_page = 20
    else:
        if page is None:
            page = 1
        if per_page is None:
            per_page = 20
    if max_per_page is not None:
        per_page = min(per_page, max_per_page)
    if page < 1:
        if error_out:
            abort(404)
        page = 1
    if per_page < 0:
        if error_out:
            abort(404)
        per_page = 20
    return page, per_page


class DistinctPagination(Pagination):
    """A page of distinct rows that QueryBooster.paginate has already fetched.

    Pagination.__init__ would run its own queries with Flask-SQLAlchemy 3's
    rules, so the fields are set directly.
    """

    def __init__(self, query, page, per_page, total, items):
        self.query = query
        self.page = page
        self.per_page = per_page
        self.max_per_page = None
        self.total = total
        self.items = items

    @property
    def pages(self):
        if self.per_page == 0 or not self.total:
            return 0
        return int(ceil(self.total / float(self.per_page)))

    def prev(self, error_out=False):
        return self.query.paginate(self.page - 1, self.per_page, error_out)

    def next(self, error_out=False):
        return self.query.paginate(self.page + 1, self.per_page, error_out)


class QueryBooster(BaseQuery):

    cls = None

    # def __init__(self, *args, **kwargs):
    #     super(QueryBooster, self).__init__(*args, **kwargs)
    #     self.model_class = self._primary_entity.mapper.class_

    @property
    def mapper_model_class(self):
        return self._primary_entity.mapper.class_

    def desc(self, attr=None):
        if attr is None:
            attr = self.mapper_model_class.primary_key_name()
        return self.order_by(getattr(self.mapper_model_class, attr).desc())

    def asc(self, attr=None):
        if attr is None:
            attr = self.mapper_model_class.primary_key_name()
        return self.order_by(getattr(self.mapper_model_class, attr))

    def last(self, *criterion, **kwargs):
        return self.filter_by(**kwargs).filter(*criterion).desc().first()

    def get_all(self, keyvals, key=None):
        if len(keyvals) == 0:
            return []
        if key is None:
            key = self.mapper_model_class.primary_key_name()
        original_keyvals = keyvals
        keyvals_set = list(set(keyvals))
        resultset = self.filter(getattr(self.mapper_model_class, key).in_(keyvals_set))
        key_result_mapping = {getattr(result, key): result for result in resultset.all()}
        return [key_result_mapping.get(kv) for kv in original_keyvals]

    # def get(self, keyval, key='id'):
    #     if keyval is None:
    #         return None
    #     if key not in self.model_class.__table__.columns:
    #         raise Exception("Not a valid key")
    #     if self.model_class.__table__.columns[key].primary_key:
    #         try:
    #             self._get_existing_condition()
    #             return self.get(keyval)
    #         except:
    #             return self.filter(getattr(self.model_class, key) == keyval).first()
    #     else:
    #         return self.filter(getattr(self.model_class, key) == keyval).first()

    def is_joined_with(self, model_class):
        return model_class in [entity.class_ for entity in self._join_entities]


    def buckets(self, bucket_size=None, offset_to_start_from=0, dont_apply_offsets_on_buckets=False):
        if dont_apply_offsets_on_buckets:
            items_count = self.count()
            while items_count > 0:
                items = self.limit(bucket_size).offset(offset_to_start_from).all()
                yield items
                items_count = self.count()
        else:
            items_count = self.offset(offset_to_start_from).count()
            no_of_buckets = items_count / bucket_size  + 1
            for bucket in range(no_of_buckets):
                items = self.limit(bucket_size).offset(offset_to_start_from + bucket*bucket_size).all()
                yield items

    def paginate(self, page=None, per_page=None, error_out=True,
                 max_per_page=None):
        """A page of distinct rows. total counts distinct rows too.

        Positional arguments are accepted (Flask-SQLAlchemy 3's paginate takes
        keywords only) and the paging rules are _page_args'.
        """
        page, per_page = _page_args(page, per_page, error_out, max_per_page)
        offset = (page - 1) * per_page
        # The 404 for a page past the end is decided on the plain rows, as before.
        if error_out and page != 1 and not self.limit(per_page).offset(offset).all():
            abort(404)
        distinct_total = self.order_by(None).distinct().count()
        items = self.distinct().limit(per_page).offset(offset).all()
        return DistinctPagination(self, page, per_page, distinct_total, items)
