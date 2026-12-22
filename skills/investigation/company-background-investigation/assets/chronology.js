;(() => {
  'use strict';
  const list = document.getElementById('timelineList');
  if (!list || document.getElementById('chronology')) return;
  let events;
  try { events = JSON.parse(document.getElementById('dossierData').textContent).timeline; }
  catch (_) { return; }
  const articles = Array.from(list.querySelectorAll(':scope > .timeline-item'));
  if (!Array.isArray(events) || !events.length || events.length !== articles.length) return;

  // Group only unambiguous calendar dates. Ranges and missing dates keep their own labels.
  function period(value) {
    const text = String(value ?? '').trim();
    const year = text.match(/^([1-9]\d{3})(?:年(?:上半年|下半年|第[一二三四1-4]季度)?|\s*Q[1-4])?$/i);
    if (year) return [year[1], 0];
    const parts = text.match(/^([1-9]\d{3})([./-])(\d{1,2})(?:\2(\d{1,2}))?$/)
      || text.match(/^([1-9]\d{3})(年)(\d{1,2})月(?:(\d{1,2})[日号])?$/);
    if (parts) {
      const [, y, , m, d] = parts;
      if (+m >= 1 && +m <= 12 && (!d || (+d > 0 && +d <= new Date(Date.UTC(+y, +m, 0)).getUTCDate()))) {
        return [y, +m];
      }
    }
    return ['', 0];
  }

  const groups = new Map();
  const entries = events.map((event, i) => {
    const [year, month] = period(event.date);
    if (!groups.has(year)) groups.set(year, { year, all: [], months: Array.from({length: 13}, () => []) });
    const group = groups.get(year);
    const entry = { group, month, article: articles[i], date: event.date, title: event.title };
    group.all.push(entry);
    group.months[month].push(entry);
    return entry;
  });
  const years = Array.from(groups.values()).sort((a, b) => (+a.year || Infinity) - (+b.year || Infinity));
  const monthPeak = Math.max(...years.map(group => Math.max(...group.months.slice(1).map(rows => rows.length))));
  const yearLabel = group => group.year ? group.year + ' 年' : '其他日期';
  const make = (tag, cls, text) => {
    const el = document.createElement(tag);
    el.className = cls;
    if (text != null) el.textContent = text;
    return el;
  };
  const root = make('div', 'chronology');
  root.id = 'chronology';
  root.setAttribute('role', 'region');
  root.setAttribute('aria-label', '事件分布');
  const calendar = make('div', 'chrono-calendar');
  const summary = make('div', 'chrono-summary');
  const links = make('div', 'chrono-links');
  summary.setAttribute('aria-live', 'polite');
  summary.setAttribute('aria-atomic', 'true');
  const index = make('div', 'chrono-index');
  index.append(summary, links);
  const annual = new Map();
  const monthly = new Map();
  let active, selected, current;
  const back = make('button', 'chrono-back');
  back.type = 'button';
  back.setAttribute('aria-label', '返回分布');
  back.addEventListener('click', () => {
    mark(current);
    const link = links.querySelector('[aria-current]');
    root.scrollIntoView({block: 'start', behavior: 'instant'});
    link.focus({preventScroll: true});
    link.scrollIntoView({block: 'nearest', behavior: 'instant'});
  });

  function choice(container, label, action) {
    const button = make('button', 'chrono-choice');
    button.type = 'button';
    button.setAttribute('aria-label', label);
    button.addEventListener('click', action);
    container.append(button);
    return button;
  }

  if (years.length > 1) {
    const header = make('div', 'chrono-header');
    const rail = make('div', 'chrono-years');
    const peak = Math.max(...years.map(g => g.all.length));
    for (const group of years) {
      const count = group.all.length + ' 件';
      const name = yearLabel(group);
      const button = choice(rail, name + '，' + count, () => showYear(group));
      button.append(make('strong', '', name), make('span', '', count));
      button.style.setProperty('--share', (100 * group.all.length / peak) + '%');
      annual.set(group, button);
    }
    header.append(make('strong', '', '共 ' + events.length + ' 件'), rail);
    root.append(header);
  }
  root.append(calendar, index);

  function showYear(group, month) {
    active = group;
    for (const [key, button] of annual) button.setAttribute('aria-pressed', String(group === key));
    calendar.replaceChildren();
    monthly.clear();
    const months = group.months;
    calendar.hidden = months[0].length === group.all.length;
    if (calendar.hidden) { showMonth(0); return; }

    const head = make('div', 'chrono-head');
    head.append(make('strong', '', yearLabel(group)), make('span', '', group.all.length + ' 件'));
    const options = make('div', 'chrono-options');
    const filter = (key, title) => {
      const button = choice(options, title, () => showMonth(key));
      button.textContent = title;
      monthly.set(key, button);
    };
    filter(null, '查看全年');
    if (months[0].length) filter(0, '未分月 ' + months[0].length + ' 件');
    head.append(options);

    const chart = make('div', 'chrono-bars');
    let latest = 0;
    for (let m = 1; m <= 12; m++) {
      const count = months[m].length;
      const label = m + '月';
      const column = count ? choice(chart, yearLabel(group) + ' ' + label + '，' + count + ' 件', () => showMonth(m))
        : make('span', 'chrono-empty');
      if (!count) {
        chart.append(column);
        column.setAttribute('aria-label', label + '未收录事件');
      } else {
        monthly.set(m, column);
        latest = m;
      }
      const plot = make('span', 'chrono-plot');
      if (count) {
        const bar = make('span', 'chrono-bar');
        bar.style.height = (count * 100 / monthPeak) + '%';
        bar.append(make('b', '', count));
        plot.append(bar);
      }
      column.append(plot, make('span', 'chrono-tick', label));
    }
    calendar.append(head, chart);
    showMonth(month ?? latest);
  }

  function showMonth(month) {
    selected = month;
    for (const [key, button] of monthly) button.setAttribute('aria-pressed', String(month === key));
    const rows = month === null ? active.all : active.months[month];
    const title = calendar.hidden ? yearLabel(active) : month === null ? '全年' : month ? month + ' 月' : '未分月';
    summary.replaceChildren(make('strong', '', title), make('span', '', rows.length + ' 件'));
    links.replaceChildren();
    links.scrollTop = 0;
    for (const row of rows) {
      const link = make('a', 'chrono-link');
      link.href = '#' + encodeURIComponent(row.article.id);
      link.append(make('span', 'chrono-date', row.date || '日期未明'), make('span', '', row.title));
      if (row === current) link.setAttribute('aria-current', 'location');
      link.addEventListener('click', e => {
        if (e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
        e.preventDefault();
        mark(row);
        row.article.tabIndex = -1;
        row.article.focus({preventScroll: true});
        row.article.scrollIntoView({block: 'start', behavior: 'instant'});
      });
      links.append(link);
    }
  }

  function mark(row) {
    current?.article.classList.remove('chrono-current');
    current = row;
    row.article.classList.add('chrono-current');
    if (back.parentElement !== row.article) row.article.prepend(back);
    if (active !== row.group) showYear(row.group, row.month);
    else if (selected !== null && selected !== row.month) showMonth(row.month);
    const rows = selected === null ? active.all : active.months[selected];
    links.querySelector('[aria-current]')?.removeAttribute('aria-current');
    links.children[rows.indexOf(row)]?.setAttribute('aria-current', 'location');
  }

  root.addEventListener('keydown', event => {
    const buttons = [...event.target.parentElement.querySelectorAll(':scope > button')];
    const i = buttons.indexOf(event.target);
    if (i < 0) return;
    const next = { ArrowLeft: i - 1, ArrowRight: i + 1, Home: 0, End: buttons.length - 1 }[event.key];
    if (next == null) return;
    event.preventDefault();
    const button = buttons[(next + buttons.length) % buttons.length];
    button.focus();
    button.click();
  });
  list.addEventListener('focusin', event => {
    const i = articles.indexOf(event.target);
    if (i >= 0 && current !== entries[i]) mark(entries[i]);
  });
  const matchHash = () => {
    const row = entries.find(item => item.article.matches(':target'));
    if (row) mark(row);
  };
  showYear(years.filter(group => group.year).pop() || years[0]);
  list.before(root);
  matchHash();
  window.addEventListener('hashchange', matchHash);
})();
