"""Decide which edition label an illustrated weekly report may display."""

import evidence
import render_report


def _id(value, field):
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ValueError(f'{field} 必须是无首尾空格的非空字符串')
    return value


def _rows(obj, field):
    rows = obj.get(field) if isinstance(obj, dict) else None
    if not isinstance(rows, list) or not rows:
        raise ValueError(f'{field} 必须是非空数组')
    return rows


def _cited_sources(doc, book):
    """Resolve page citations to checked originals, independently of the article count."""
    catalog = {}
    for entry in _rows(doc, 'sources'):
        if not isinstance(entry, dict):
            raise ValueError('sources 每条来源须包含 id、ledger_id 和 url')
        key = _id(entry.get('id'), 'sources.id')
        if key in catalog:
            raise ValueError(f'来源 ID 重复 {key}')
        ledger_id = _id(entry.get('ledger_id'), f'{key}.ledger_id')
        kind, row = book.by_id.get(ledger_id, (None, {}))
        checked = ((kind == 'articles' and row.get('status') in ('full', 'page_verified'))
                   or (kind == 'objects' and row.get('status') == 'coded'))
        if not checked:
            raise ValueError(f'{key} 未对应主账已核原件或已编码对象 {ledger_id}')
        url = entry.get('url')
        if not isinstance(url, str) or not url.strip() or url != row.get('url'):
            raise ValueError(f'{key} 的 url 与主账 {ledger_id} 不一致')
        catalog[key] = ledger_id

    cited = set()
    for page_no, page in enumerate(_rows(doc, 'pages'), 1):
        for key in _rows(page, 'sources'):
            if _id(key, f'第 {page_no} 页来源 ID') not in catalog:
                raise ValueError(f'第 {page_no} 页引用未知来源 {key}')
            cited.add(catalog[key])
    return len(cited)


def verify(doc, report=None, audit=None, search=None):
    """Return the label and, for full editions, coverage from the bound private build."""
    edition = doc.get('edition') if isinstance(doc, dict) else None
    if edition == 'sample':
        note = doc.get('scope_note')
        if not isinstance(note, str) or not note.strip():
            raise ValueError('调研样报须填写 scope_note，说明实际调研范围')
        return {'label': '调研样报'}
    if edition != 'full':
        raise ValueError('edition 只接受 sample 或 full')
    if report is None or audit is None or search is None:
        raise ValueError('正式周报须同时提供原报告、证据审计和检索审计')

    try:
        book = render_report.Report(report, audit, public=False, search_audit=search)
        book.build()  # Section gaps set the draft flag during the private build.
    except (OSError, LookupError, TypeError, AttributeError, ArithmeticError, RecursionError) as exc:
        raise ValueError(f'研究版构建失败，检查报告、主账及两项审计文件。{exc}') from exc

    if book.r['demo'] or book.plan['mode'] != 'full':
        raise ValueError('正式周报须使用非演示的 full 研究版')
    if 'as_of' in doc and evidence.time(doc['as_of']) != evidence.time(book.plan['as_of']):
        raise ValueError('正式周报的 as_of 与主账截稿时间不一致')
    if (book.short or book.a['status'] != 'complete' or book.search['status'] != 'complete'
            or book.search.get('issues')):
        raise ValueError('正式周报须通过证据与检索审计，并完成草稿中的缺项和复核')
    confirmed = book.search['funnel'].get('confirmed_distinct')
    target = book.plan['article_target']
    if type(confirmed) is not int or confirmed < max(5000, target):
        raise ValueError(f'正式周报要求 confirmed_distinct 至少为 {max(5000, target)}')
    return dict(label='正式周报', confirmed_distinct=confirmed, target=target,
                input_sha256=book.trace['input_sha256'],
                search_audit_sha256=book.trace['search_audit_sha256'],
                cited_sources=_cited_sources(doc, book))
