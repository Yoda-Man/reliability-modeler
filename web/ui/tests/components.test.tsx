// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import LogsView from '@/components/LogsView';
import ConfigView from '@/components/ConfigView';
import AgentsView from '@/components/AgentsView';
import Dashboard, { computeMTBFOverTime, riskLandscape } from '@/components/Dashboard';
import PrivacyPolicy from '@/components/PrivacyPolicy';
import SentryView from '@/components/SentryView';
import TrendsView from '@/components/TrendsView';
import FailureNetworkGraph, { layoutNetwork } from '@/components/FailureNetworkGraph';
import TopIssues from '@/components/TopIssues';
import type { AnalysisResults, CategorizedFailure, GraphReport, TopIssue, TrendRun } from '@/lib/types';

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

// Recharts' ResponsiveContainer needs ResizeObserver, which jsdom lacks.
class NoopResizeObserver {
  observe() {}
  unobserve() {}
  disconnect() {}
}

describe('LogsView', () => {
  // spec: dashboard/Request fails
  it('shows an error state with status and detail on a non-OK response', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => jsonResponse({ detail: 'Failed to reach the API' }, 502)));
    render(<LogsView />);
    const alert = await screen.findByRole('alert');
    expect(alert.textContent).toContain('HTTP 502');
    expect(alert.textContent).toContain('Failed to reach the API');
    expect(screen.queryByText('No Analysis History Found')).toBeNull();
  });

  it('shows the empty state (not an error) when there are no logs', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => jsonResponse({ total: 0, logs: [] })));
    render(<LogsView />);
    expect(await screen.findByText('No Analysis History Found')).toBeTruthy();
    expect(screen.queryByRole('alert')).toBeNull();
  });
});

describe('ConfigView', () => {
  it('shows save failures inline using the API detail', async () => {
    const fetchMock = vi.fn(async (_url: string, init?: RequestInit) => {
      if (init?.method === 'POST') return jsonResponse({ detail: 'Invalid taxonomy format' }, 400);
      return jsonResponse({ content: 'Net [timeout]', settings: { multi_label: false, optimization_method: 'TNC', tolerance: 1e-6 } });
    });
    vi.stubGlobal('fetch', fetchMock);
    render(<ConfigView />);
    fireEvent.click(await screen.findByText('Save Changes'));
    const alert = await screen.findByRole('alert');
    expect(alert.textContent).toContain('HTTP 400: Invalid taxonomy format');

    const post = fetchMock.mock.calls.find(([, init]) => init?.method === 'POST');
    expect(JSON.parse(String(post?.[1]?.body))).toEqual({
      content: 'Net [timeout]',
      settings: { multi_label: false, optimization_method: 'TNC', tolerance: 1e-6 },
    });
  });
});

describe('AgentsView', () => {
  it('shows every client setup and copies a command', async () => {
    const writeText = vi.fn(async () => undefined);
    vi.stubGlobal('navigator', { clipboard: { writeText } });
    render(<AgentsView />);
    expect(screen.getByText('Claude Code')).toBeTruthy();
    expect(screen.getByText(/Yodaman, Claude Desktop/)).toBeTruthy();
    expect(screen.getByText(/mcp_servers\.reliability-modeler/)).toBeTruthy();
    fireEvent.click(screen.getAllByRole('button', { name: 'Copy to clipboard' })[1]);
    expect(writeText).toHaveBeenCalledWith(expect.stringContaining('claude mcp add reliability-modeler'));
  });
});

describe('LogsView search', () => {
  it('says "No matches on this page" instead of the empty-history state', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => jsonResponse({
      total: 1,
      logs: [{ id: 'AN-1', date: '2026-01-01', file: 'sentry:org/web', status: 'Completed', summary: { total_failures: 3, duration_hours: 1 } }],
    })));
    render(<LogsView />);
    await screen.findByText('sentry:org/web');
    fireEvent.change(screen.getByPlaceholderText('Search this page...'), { target: { value: 'nope' } });
    expect(screen.getByText('No matches on this page')).toBeTruthy();
    expect(screen.queryByText('No Analysis History Found')).toBeNull();
  });
});

function failures(n: number): CategorizedFailure[] {
  return Array.from({ length: n }, (_, i) => [
    new Date(Date.UTC(2026, 0, 1, 0, i)).toISOString(), i, 'Network', `event-${i}`,
  ] as CategorizedFailure);
}

function results(overrides: Partial<AnalysisResults> = {}): AnalysisResults {
  return {
    id: 'AN-20260101-000000-abcdef',
    summary: { total_failures: 500, duration_hours: 100, start_time: '2026-01-01T00:00:00Z' },
    models: [{ id: 'go', name: 'Goel-Okumoto', aic: 10, total_expected_failures: 520, expected_failures: 17.4, parameters: {} }],
    plots: {},
    categorized_failures: failures(100),
    categorized_total: 500,
    future_hours: 1500,
    truncated: false,
    ...overrides,
  };
}

describe('Dashboard', () => {
  // spec: dashboard/No model on the dashboard
  it('renders without crashing when no model could be fitted', () => {
    vi.stubGlobal('ResizeObserver', NoopResizeObserver);
    render(<Dashboard data={results({ models: [] })} />);
    expect(screen.getByRole('status').textContent).toContain('No model could be fitted to this data');
    expect(screen.getByText('Total Failures')).toBeTruthy();
    expect(screen.getByText('500')).toBeTruthy();
  });

  // spec: dashboard/Charts show a sample
  // spec: dashboard/Expected failures are shown
  it('lists recent events newest first, captions truncated samples and shows the run horizon', () => {
    vi.stubGlobal('ResizeObserver', NoopResizeObserver);
    render(<Dashboard data={results({ truncated: true })} />);
    const events = screen.getAllByText(/^event-\d+$/).map(el => el.textContent);
    expect(events.length).toBe(50);
    expect(events[0]).toBe('event-99');
    expect(events[49]).toBe('event-50');
    expect(screen.getAllByText('(most recent 100 of 500 events)').length).toBeGreaterThan(0);
    expect(screen.getByRole('note').textContent).toContain("Sentry's event cap was hit");
    expect(screen.getByText(/Projected 1500h into the future/)).toBeTruthy();
    expect(screen.getByText('17')).toBeTruthy();
    expect(screen.getByText('In the next 1500h')).toBeTruthy();
    expect(screen.queryByRole('slider')).toBeNull();
  });
});

describe('SentryView', () => {
  it('lets the days field be cleared and sends the horizon with the request', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => jsonResponse({ configured: false, source: 'none', token_type: 'none' })));
    const onAnalyze = vi.fn(async () => undefined);
    render(<SentryView onAnalyze={onAnalyze} isLoading={false} />);
    await screen.findByText('Not connected');
    fireEvent.change(screen.getByPlaceholderText('e.g. my-company'), { target: { value: 'acme' } });
    fireEvent.change(screen.getByPlaceholderText('e.g. web-app'), { target: { value: 'web' } });
    const days = screen.getByLabelText(/Look-back Window/) as HTMLInputElement;
    fireEvent.change(days, { target: { value: '' } });
    expect(days.value).toBe('');
    fireEvent.click(screen.getByText('Pull & Analyze'));
    expect((await screen.findByRole('alert')).textContent).toContain('Days must be');
    expect(onAnalyze).not.toHaveBeenCalled();

    fireEvent.change(days, { target: { value: '7' } });
    fireEvent.change(screen.getByLabelText(/Forecast Horizon/), { target: { value: '2500' } });
    fireEvent.click(screen.getByText('Pull & Analyze'));
    await vi.waitFor(() => expect(onAnalyze).toHaveBeenCalledWith('acme', 'web', 7, 2500));
  });
});

describe('Sentry connection and pickers', () => {
  it('connects a token from the UI without ever showing it again', async () => {
    const calls: Array<{ url: string; body?: string }> = [];
    vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
      calls.push({ url, body: init?.body as string | undefined });
      if (url === '/api/config/sentry' && init?.method === 'POST') {
        return jsonResponse({ configured: true, source: 'ui', token_type: 'personal', organizations: 2 });
      }
      if (url === '/api/config/sentry') return jsonResponse({ configured: false, source: 'none', token_type: 'none' });
      return jsonResponse({ organizations: [] });
    }));
    render(<SentryView onAnalyze={vi.fn(async () => undefined)} isLoading={false} />);
    const input = await screen.findByLabelText('Sentry auth token') as HTMLInputElement;
    expect(input.type).toBe('password');
    fireEvent.change(input, { target: { value: 'sntryu_secret' } });
    fireEvent.click(screen.getByRole('button', { name: 'Connect' }));
    expect((await screen.findByRole('status')).textContent).toContain('can see 2 organization(s)');
    expect(screen.getByText('Connected')).toBeTruthy();
    expect(JSON.parse(calls.find(c => c.body)!.body!)).toEqual({ token: 'sntryu_secret' });
    expect((screen.getByLabelText('Replace token') as HTMLInputElement).value).toBe('');
    expect(screen.getByRole('button', { name: 'Remove' })).toBeTruthy();
  });

  it('hides the token form when the server sets SENTRY_AUTH_TOKEN', async () => {
    vi.stubGlobal('fetch', vi.fn(async (url: string) => url === '/api/config/sentry'
      ? jsonResponse({ configured: true, source: 'environment', token_type: 'personal' })
      : jsonResponse({ organizations: [] })));
    render(<SentryView onAnalyze={vi.fn(async () => undefined)} isLoading={false} />);
    expect((await screen.findByText(/set on the server/)).textContent).toContain('Change it there');
    expect(screen.queryByLabelText(/token/i)).toBeNull();
  });

  // spec: dashboard/Pick a project
  it('offers every organization, then the chosen organization\'s projects', async () => {
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      if (url === '/api/config/sentry') return jsonResponse({ configured: true, source: 'ui', token_type: 'personal' });
      if (url === '/api/ingest/sentry/organizations') return jsonResponse({ count: 2, organizations: [
        { slug: 'acme-shop', name: 'Acme Shop', region: 'https://de.sentry.io/api/0' },
        { slug: 'acme-labs', name: 'Acme Labs', region: 'https://us.sentry.io/api/0' },
      ] });
      if (url === '/api/ingest/sentry/projects?org=acme-shop') return jsonResponse({ org: 'acme-shop', count: 2,
        projects: [{ slug: 'dotnet', name: 'dotnet' }, { slug: 'flutter', name: 'flutter' }] });
      return jsonResponse({ detail: 'unexpected' }, 404);
    }));
    const { container } = render(<SentryView onAnalyze={vi.fn(async () => undefined)} isLoading={false} />);
    await screen.findByText('2 organizations available. Click the field to pick one.');
    const orgOptions = [...container.querySelectorAll('#sentry-org-options option')].map(o => (o as HTMLOptionElement).value);
    expect(orgOptions).toEqual(['acme-shop', 'acme-labs']);
    fireEvent.change(screen.getByLabelText('Organization'), { target: { value: 'acme-shop' } });
    await screen.findByText('2 projects in acme-shop.');
    const projectOptions = [...container.querySelectorAll('#sentry-project-options option')].map(o => (o as HTMLOptionElement).value);
    expect(projectOptions).toEqual(['dotnet', 'flutter']);
  });
});

describe('TrendsView', () => {
  const run = (id: string, file: string, mtbf: number): TrendRun => ({
    id, date: `2026-01-0${id.slice(-1)} 00:00`, file, total_failures: 10, duration_hours: 10, mtbf_hours: mtbf, failure_rate_per_hour: 1 / mtbf,
  });

  it('shows the trend per source when the response has groups', async () => {
    vi.stubGlobal('ResizeObserver', NoopResizeObserver);
    const a = [run('r1', 'sentry:org/a', 1), run('r2', 'sentry:org/a', 2)];
    const b = [run('r3', 'sentry:org/b', 4), run('r4', 'sentry:org/b', 2)];
    vi.stubGlobal('fetch', vi.fn(async () => jsonResponse({
      runs: [...a, ...b], trend: 'degrading', mtbf_change_pct: -50, rate_change_pct: 100, num_runs: 2,
      groups: [
        { file: 'sentry:org/a', runs: a, trend: 'improving', mtbf_change_pct: 100, rate_change_pct: -50, num_runs: 2 },
        { file: 'sentry:org/b', runs: b, trend: 'degrading', mtbf_change_pct: -50, rate_change_pct: 100, num_runs: 2 },
      ],
    })));
    render(<TrendsView />);
    expect(await screen.findByText(/MTBF Degrading/)).toBeTruthy();
    fireEvent.change(screen.getByLabelText('Source'), { target: { value: 'sentry:org/a' } });
    expect(screen.getByText(/MTBF Improving/)).toBeTruthy();
  });

  it('still works when groups is absent', async () => {
    vi.stubGlobal('ResizeObserver', NoopResizeObserver);
    vi.stubGlobal('fetch', vi.fn(async () => jsonResponse({
      runs: [run('r1', 'x', 1), run('r2', 'x', 2)], trend: 'improving', mtbf_change_pct: 100, num_runs: 2,
    })));
    render(<TrendsView />);
    expect(await screen.findByText(/MTBF Improving/)).toBeTruthy();
    expect(screen.queryByLabelText('Source')).toBeNull();
  });
});

const network: GraphReport = {
  keystone_categories: [{ name: 'Database', pagerank: 0.5, is_bridge: true }],
  top_cascade: { chain: 'Database → Network', confidence: 0.6 },
  num_communities: 2,
  graph_density: 0.5,
  graph_json: {
    nodes: [
      { id: 'Database', pagerank: 0.5, degree: 9, community: 0 },
      { id: 'Network', pagerank: 0.3, degree: 6, community: 0 },
      { id: 'Memory', pagerank: 0.2, degree: 3, community: 1 },
    ],
    edges: [{ source: 'Database', target: 'Network', weight: 5, jaccard: 0.4 }],
    cascade_edges: [
      { source: 'Database', target: 'Network', weight: 4, confidence: 0.6, avg_latency: 0.5 },
      { source: 'Memory', target: 'Database', weight: 1, confidence: 0.2, avg_latency: 1.5 },
    ],
  },
};

describe('FailureNetworkGraph', () => {
  it('lays nodes out inside the canvas, grouped by community, biggest PageRank largest', () => {
    const pos = layoutNetwork(network.graph_json!, 560);
    expect(pos.map(p => p.id)).toEqual(['Database', 'Network', 'Memory']);
    for (const p of pos) {
      expect(p.x - p.r).toBeGreaterThanOrEqual(0);
      expect(p.x + p.r).toBeLessThanOrEqual(560);
      expect(p.y - p.r).toBeGreaterThanOrEqual(0);
      expect(p.y + p.r).toBeLessThanOrEqual(560);
    }
    expect(pos[0].r).toBeGreaterThan(pos[2].r);
  });

  // spec: dashboard/Select a category
  it('shows the cascades of a clicked category, and the Dashboard renders the card', () => {
    vi.stubGlobal('ResizeObserver', NoopResizeObserver);
    render(<FailureNetworkGraph graphReport={network} palette={['#3b82f6', '#10b981']} />);
    fireEvent.click(screen.getByRole('button', { name: /^Database, PageRank 0\.500, keystone, bridge$/ }));
    expect(screen.getByText('Triggers')).toBeTruthy();
    expect(screen.getByText('Triggered by')).toBeTruthy();
    expect(screen.getByText('60% · 0.5h')).toBeTruthy();
    cleanup();
    render(<Dashboard data={results({ graph_report: network })} />);
    expect(screen.getByRole('img', { name: 'Failure network of 3 categories' })).toBeTruthy();
  });
});

const issue = (id: string, title: string, count: number, share: number, extra: Partial<TopIssue> = {}): TopIssue => ({
  group_id: id, project: 'web', title, culprit: `app.${id}`, location: null, category: 'Network', count, share,
  first_seen: '2026-01-01T00:00:00Z', last_seen: '2026-01-02T00:00:00Z', burst: false, sentry_url: null, ...extra,
});

describe('TopIssues and warnings', () => {
  it('renders issues in the given order with share, burst badge and Sentry link', () => {
    vi.stubGlobal('ResizeObserver', NoopResizeObserver);
    const issues = [
      issue('2', 'Second biggest by id but first', 300, 0.6, { burst: true, sentry_url: 'https://acme.sentry.io/issues/2/' }),
      issue('1', 'TypeError: x is undefined', 50, 0.1),
    ];
    render(<Dashboard data={results({ top_issues: issues })} />);
    expect(screen.getByText('Fix these first — each row is one bug in Sentry.')).toBeTruthy();
    const titles = screen.getAllByTitle(/Second biggest|TypeError/).map(el => el.textContent);
    expect(titles).toEqual(['Second biggest by id but first', 'TypeError: x is undefined']);
    expect(screen.getByText('300 · 60%')).toBeTruthy();
    expect(screen.getByText('50 · 10%')).toBeTruthy();
    expect(screen.getByText('app.2')).toBeTruthy();
    expect(screen.getAllByText('burst').length).toBe(1);
    const links = screen.getAllByRole('link', { name: /Sentry/ });
    expect(links.length).toBe(1);
    expect(links[0].getAttribute('href')).toBe('https://acme.sentry.io/issues/2/');
    expect(links[0].getAttribute('target')).toBe('_blank');
    expect(links[0].getAttribute('rel')).toBe('noopener noreferrer');
  });

  it('is hidden when there are no issues', () => {
    const { container } = render(<TopIssues issues={[]} />);
    expect(container.innerHTML).toBe('');
    render(<TopIssues />);
    expect(screen.queryByText('Top Issues')).toBeNull();
  });

  it('renders warnings as notes, ignored titles, and only one truncated note', () => {
    vi.stubGlobal('ResizeObserver', NoopResizeObserver);
    render(<Dashboard data={results({
      truncated: true,
      warnings: [
        { code: 'dominant_issue', message: 'One issue is 60% of all events.' },
        { code: 'noise_ignored', message: '12 events were ignored as noise.' },
        { code: 'truncated', message: 'Backend truncated message.' },
      ],
      ignored: { count: 12, top_titles: [{ title: 'miner.invalid', count: 12 }] },
    })} />);
    const notes = screen.getAllByRole('note').map(n => n.textContent);
    expect(notes.length).toBe(3);
    expect(notes[0]).toContain("Sentry's event cap was hit");
    expect(notes[1]).toContain('One issue is 60% of all events.');
    expect(notes[2]).toContain('12 event(s) ignored by the taxonomy');
    expect(notes[2]).toContain('12 × miner.invalid');
    expect(screen.queryByText('Backend truncated message.')).toBeNull();
  });

  it('still renders an older response without the new fields', () => {
    vi.stubGlobal('ResizeObserver', NoopResizeObserver);
    render(<Dashboard data={results()} />);
    expect(screen.getByText('Total Failures')).toBeTruthy();
    expect(screen.queryByText('Top Issues')).toBeNull();
    expect(screen.queryByRole('note')).toBeNull();
  });
});

describe('Figures are never invented', () => {
  const summary = (total_failures: number, duration_hours: number) =>
    render(<Dashboard data={results({ summary: { total_failures, duration_hours, start_time: '2026-01-01T00:00:00Z' } })} />);

  // spec: dashboard/Centrality unknown
  it('leaves categories without a centrality out of the risk landscape', () => {
    const rows = [...failures(3), ['2026-01-01T00:00:00Z', 4, 'Unplaced', 'x'] as CategorizedFailure];
    expect(riskLandscape(rows, network).map(r => [r.name, r.failures, r.centrality])).toEqual([['Network', 3, 0.3]]);
    expect(riskLandscape(rows, null)).toEqual([]);
  });

  // spec: dashboard/Short period
  it('computes the rate for periods under one hour', () => {
    vi.stubGlobal('ResizeObserver', NoopResizeObserver);
    summary(10, 0.5);
    expect(screen.getByText('20/h')).toBeTruthy();
    expect(screen.getByText('0.05h')).toBeTruthy();
  });

  // spec: dashboard/Single failure
  it('shows no time between failures for a single failure', () => {
    vi.stubGlobal('ResizeObserver', NoopResizeObserver);
    summary(1, 50);
    expect(screen.getByText('MTBF').previousSibling?.textContent).toBe('N/A');
  });

  // spec: dashboard/Newest failures in the chart
  it('ends the MTBF chart at the newest failures', () => {
    const rows = failures(25); // one per hour, then a burst
    for (let i = 20; i < 25; i++) rows[i][1] = 20 + (i - 20) / 10;
    const points = computeMTBFOverTime(rows, 10);
    expect(points[points.length - 1].hour).toBe(20.4);
    expect(points.map(p => p.hour)).toEqual([...points.map(p => p.hour)].sort((a, b) => a - b));
    expect(computeMTBFOverTime(failures(3), 10)).toEqual([]);
  });

  // spec: issue-insights/Rare issue
  it('shows small shares as <1%', () => {
    render(<TopIssues issues={[issue('1', 'Rare', 3, 0.003)]} />);
    expect(screen.getByText('3 · <1%')).toBeTruthy();
  });
});

describe('Trends and archive with unusual data', () => {
  // spec: dashboard/No comparable runs
  it('gives no verdict when runs were measured differently', async () => {
    vi.stubGlobal('ResizeObserver', NoopResizeObserver);
    const runs = ['r1', 'r2'].map(id => ({ id, date: id, file: 'sentry:o/p', total_failures: 5, duration_hours: 10, mtbf_hours: 2, failure_rate_per_hour: 0.5 }));
    vi.stubGlobal('fetch', vi.fn(async () => jsonResponse({ runs, trend: 'single_run', num_runs: 2,
      groups: [{ file: 'sentry:o/p', runs, trend: 'single_run', num_runs: 2 }] })));
    render(<TrendsView />);
    expect(await screen.findByText(/cannot be compared/)).toBeTruthy();
    expect(screen.queryByText(/Stable|%/)).toBeNull();
    expect(screen.getAllByText('0.5/h').length).toBe(2);
  });

  const entry = (id: string) => ({ id, date: '2026-01-01 00:00', file: 'sentry://o/p', status: 'Completed', summary: { total_failures: 3, duration_hours: 5 } });

  // spec: dashboard/Entry without details
  it('lists damaged entries next to good ones', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => jsonResponse({ total: 2, logs: [entry('good'), { id: 'bad', date: '', file: null, status: '', summary: null }] })));
    render(<LogsView />);
    expect(await screen.findByText('bad')).toBeTruthy();
    expect(screen.getAllByText('n/a').length).toBe(3);
    fireEvent.change(screen.getByLabelText('Search this page'), { target: { value: 'good' } });
    expect(screen.queryByText('bad')).toBeNull();
    expect(screen.getByText('good')).toBeTruthy();
  });

  // spec: analysis-history/Page no longer exists
  // spec: dashboard/Archive controls
  it('falls back to the last page that still has runs', async () => {
    let expired = false;
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      const offset = Number(new URL(url, 'http://x').searchParams.get('offset'));
      if (expired && offset > 0) return jsonResponse({ total: 1, logs: [] });
      return jsonResponse({ total: expired ? 1 : 120, logs: [entry(`run-at-${offset}`)] });
    }));
    render(<LogsView />);
    await screen.findByText('run-at-0');
    fireEvent.click(screen.getByRole('button', { name: 'Next page' }));
    await screen.findByText('run-at-50');
    expired = true;
    fireEvent.click(screen.getByRole('button', { name: 'Next page' }));
    expect(await screen.findByText('run-at-0')).toBeTruthy();
    expect(screen.queryByRole('button', { name: 'Previous page' })).toBeNull(); // one page left
  });
});

describe('Names, messages and in-app text', () => {
  // spec: dashboard/Settings controls
  it('names every settings control', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => jsonResponse({ content: 'A [b]', settings: { multi_label: false, optimization_method: 'L-BFGS-B', tolerance: 1e-6 } })));
    render(<ConfigView />);
    const toggle = await screen.findByRole('switch', { name: 'Multi-label tagging' });
    expect(toggle.getAttribute('aria-checked')).toBe('false');
    fireEvent.click(toggle);
    expect(toggle.getAttribute('aria-checked')).toBe('true');
    for (const name of ['Fault taxonomy rules', 'Optimization Algorithm', 'Fitting Tolerance']) expect(screen.getByLabelText(name)).toBeTruthy();
  });

  // spec: dashboard/Listing works again
  it('clears a listing error once a later listing succeeds', async () => {
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      if (url === '/api/config/sentry') return jsonResponse({ configured: true, source: 'ui', token_type: 'personal' });
      if (url.endsWith('/organizations')) return jsonResponse({ count: 2, organizations: ['bad-org', 'good-org'].map(slug => ({ slug, name: slug, region: '' })) });
      if (url.endsWith('org=bad-org')) return jsonResponse({ detail: 'Sentry said no' }, 502);
      return jsonResponse({ org: 'good-org', count: 1, projects: [{ slug: 'web', name: 'web' }] });
    }));
    render(<SentryView onAnalyze={vi.fn(async () => undefined)} isLoading={false} />);
    await screen.findByText(/2 organizations available/);
    fireEvent.change(screen.getByLabelText('Organization'), { target: { value: 'bad-org' } });
    await screen.findByText(/Sentry said no/);
    fireEvent.change(screen.getByLabelText('Organization'), { target: { value: 'good-org' } });
    await screen.findByText('1 project in good-org.');
    expect(screen.queryByText(/Sentry said no/)).toBeNull();
  });

  // spec: documentation/Data shared with an agent
  it('says that a connected agent sends results to its provider', () => {
    render(<PrivacyPolicy />);
    expect(screen.getByText(/If you connect an AI agent.*sent to that agent and its provider/)).toBeTruthy();
    expect(document.body.textContent).not.toMatch(/guaranteed|certif/i);
  });
});
