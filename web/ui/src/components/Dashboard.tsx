'use client';
/* eslint-disable @next/next/no-img-element -- plots are inline base64 PNGs returned by the API */

import React, { useState, useMemo } from 'react';
import {
    XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
    BarChart, Bar, Area, Cell, ScatterChart, Scatter,
    ZAxis, ComposedChart
} from 'recharts';
import {
    Activity, TrendingDown, AlertTriangle, CheckCircle,
    HelpCircle, Clock, Target, Zap, Network, ChevronDown,
    ChevronUp, FileText, CalendarClock
} from 'lucide-react';

// ── Types ───────────────────────────────────────────────────────────────────

import type { AnalysisResults, CategorizedFailure, GraphReport } from '@/lib/types';
import FailureNetworkGraph from '@/components/FailureNetworkGraph';
import TopIssues, { AnalysisWarnings } from '@/components/TopIssues';

// ── Color Palette ───────────────────────────────────────────────────────────

const CATEGORY_COLORS = [
    '#3b82f6', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6',
    '#ec4899', '#06b6d4', '#f97316', '#84cc16', '#14b8a6',
    '#6366f1', '#d946ef', '#0ea5e9',
];

// ── Helpers ──────────────────────────────────────────────────────────────────

function buildCategoryCounts(categorized: CategorizedFailure[]) {
    const counts: Record<string, number> = {};
    for (const row of categorized) {
        const cats = (row[2] || '').split(',').map((c: string) => c.trim()).filter(Boolean);
        for (const c of cats) {
            counts[c] = (counts[c] || 0) + 1;
        }
    }
    return Object.entries(counts)
        .map(([name, value]) => ({ name, value }))
        .sort((a, b) => b.value - a.value);
}

function buildHeatmapData(categorized: CategorizedFailure[]) {
    // Build hour-of-day × day-of-week heatmap from ISO timestamps in row[0]
    const grid: number[][] = Array.from({ length: 7 }, () => Array(24).fill(0));
    let total = 0;
    for (const row of categorized) {
        try {
            const dt = new Date(row[0]);
            if (isNaN(dt.getTime())) continue;
            const day = dt.getDay(); // 0=Sun, 6=Sat
            const hour = dt.getHours();
            grid[day][hour]++;
            total++;
        } catch { continue; }
    }
    const maxVal = Math.max(1, ...grid.flat());
    return { grid, maxVal, total };
}

const DAY_LABELS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
const HOUR_LABELS = Array.from({ length: 24 }, (_, i) => `${i}h`);

export function computeMTBFOverTime(categorized: CategorizedFailure[], windowSize: number = 10) {
    const points: Array<{ hour: number; mtbf: number }> = [];
    // Step back from the end, so the last window always covers the newest failures.
    for (let end = categorized.length; end >= Math.max(2, windowSize); end -= Math.max(1, Math.floor(windowSize / 2))) {
        const times = categorized.slice(end - windowSize, end).map(r => Number(r[1])).sort((x, y) => x - y);
        const last = times[times.length - 1];
        points.unshift({ hour: last, mtbf: parseFloat(((last - times[0]) / (times.length - 1)).toFixed(2)) });
    }
    return points;
}

/** Categories by failure count and centrality. Those without a centrality are left out: their position is unknown. */
export function riskLandscape(categorized: CategorizedFailure[], graphReport?: GraphReport | null) {
    const centrality = new Map((graphReport?.graph_json?.nodes ?? []).map(n => [n.id, n.pagerank]));
    return buildCategoryCounts(categorized).flatMap(({ name, value }) => {
        const c = centrality.get(name);
        return c === undefined ? [] : [{ name, failures: value, centrality: c, impact: value * c }];
    }).slice(0, 8);
}

/** Three significant digits, so small rates don't round to zero. */
function short(value: number): string {
    return Number(value.toPrecision(3)).toString();
}

// ── Sub-components ──────────────────────────────────────────────────────────

function KPICard({ title, value, icon, description, tooltip }: {
    title: string; value: string; icon: React.ReactNode; description: string; tooltip: string;
}) {
    const [showTooltip, setShowTooltip] = useState(false);
    return (
        <div className="p-5 rounded-2xl bg-slate-900/50 border border-slate-800/50 backdrop-blur-xl hover:border-slate-700 transition-all group relative">
            <div className="flex items-center justify-between mb-3">
                <div className="p-2 rounded-lg bg-slate-800/50">{icon}</div>
                <div className="relative" onMouseEnter={() => setShowTooltip(true)} onMouseLeave={() => setShowTooltip(false)}>
                    <HelpCircle className="w-3 h-3 text-slate-600 hover:text-slate-400 cursor-help" />
                    {showTooltip && (
                        <div className="absolute bottom-full right-0 mb-2 w-48 p-3 rounded-xl bg-slate-950 border border-slate-800 text-[10px] text-slate-400 leading-relaxed shadow-2xl z-50">
                            {tooltip}
                        </div>
                    )}
                </div>
            </div>
            <div className="space-y-1">
                <h4 className="text-2xl font-bold text-white tracking-tight">{value}</h4>
                <p className="text-sm font-medium text-slate-300">{title}</p>
                <p className="text-xs text-slate-500">{description}</p>
            </div>
        </div>
    );
}

function GraphInsightCard({ graphReport }: { graphReport: GraphReport | null | undefined }) {
    const [expanded, setExpanded] = useState(false);
    if (!graphReport?.keystone_categories?.length) {
        return (
            <div className="p-6 rounded-2xl bg-slate-900/50 border border-slate-800/50 backdrop-blur-xl">
                <div className="flex items-center space-x-2 mb-2">
                    <Network className="w-4 h-4 text-slate-500" />
                    <h3 className="text-sm font-semibold text-slate-400">Fault Network Intelligence</h3>
                </div>
                <p className="text-xs text-slate-500">{graphReport ? 'No category stands out: failures are spread evenly.' : 'Needs at least 5 failures in 2 or more categories.'}</p>
            </div>
        );
    }

    return (
        <div className="p-6 rounded-2xl bg-gradient-to-br from-indigo-600/5 to-purple-600/10 border border-indigo-500/20 backdrop-blur-xl">
            <div className="flex items-center justify-between mb-4">
                <div className="flex items-center space-x-2">
                    <Network className="w-4 h-4 text-indigo-400" />
                    <h3 className="text-sm font-semibold text-white">Fault Network Intelligence</h3>
                </div>
                <button onClick={() => setExpanded(!expanded)} className="text-xs text-indigo-400 hover:text-indigo-300 flex items-center space-x-1">
                    <span>{expanded ? 'Collapse' : 'Details'}</span>
                    {expanded ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
                </button>
            </div>

            {/* Keystone categories */}
            <div className="grid grid-cols-2 gap-3 mb-3">
                {graphReport.keystone_categories.slice(0, 4).map(cat => (
                    <div key={cat.name} className="flex items-center justify-between p-2.5 rounded-lg bg-slate-800/40 border border-slate-700/30">
                        <div className="flex items-center space-x-2 min-w-0">
                            <div className="w-1.5 h-1.5 rounded-full bg-indigo-400 shrink-0" />
                            <span className="text-xs font-medium text-slate-200 truncate">{cat.name}</span>
                        </div>
                        <span className="text-[10px] font-mono text-indigo-400 ml-2 shrink-0">
                            PR {cat.pagerank.toFixed(3)}
                            {cat.is_bridge ? ' 🔗' : ''}
                        </span>
                    </div>
                ))}
            </div>

            {/* Top cascade */}
            {graphReport.top_cascade && (
                <div className="p-3 rounded-lg bg-amber-500/5 border border-amber-500/10 mb-3">
                    <p className="text-[10px] text-amber-400 uppercase tracking-widest font-bold mb-1">Top Cascade</p>
                    <p className="text-xs text-slate-300 font-mono">{graphReport.top_cascade.chain}</p>
                    <p className="text-[10px] text-slate-500 mt-0.5">
                        Confidence: {(graphReport.top_cascade.confidence * 100).toFixed(1)}%
                    </p>
                </div>
            )}

            {/* Expanded details */}
            {expanded && graphReport.graph_json && (
                <div className="mt-3 pt-3 border-t border-slate-800 space-y-2">
                    <p className="text-[10px] text-slate-500">
                        {graphReport.graph_json.nodes.length} categories · {graphReport.graph_json.edges.length} co-occurrence edges · {graphReport.graph_json.cascade_edges.length} cascade edges
                    </p>
                    <p className="text-[10px] text-slate-500">
                        {graphReport.num_communities} communities · density {graphReport.graph_density.toFixed(3)}
                    </p>
                </div>
            )}
        </div>
    );
}

/** Caption for charts built from categorized_failures when the API sent only the most recent slice. */
function sampleCaption(shown: number, total: number | undefined): string | null {
    return total !== undefined && total > shown ? `most recent ${shown} of ${total} events` : null;
}

function SampleNote({ caption }: { caption: string | null }) {
    return caption ? <span className="text-[10px] text-amber-400/80 font-normal">({caption})</span> : null;
}

function RiskBubbleChart({ categorized, graphReport, caption }: { categorized: CategorizedFailure[]; graphReport?: GraphReport | null; caption: string | null }) {
    const data = useMemo(() => riskLandscape(categorized, graphReport), [categorized, graphReport]);

    if (data.length === 0) return null;

    return (
        <div className="p-6 rounded-2xl bg-slate-900/50 border border-slate-800/50 backdrop-blur-xl">
            <h3 className="text-sm font-semibold text-white mb-4 flex items-center space-x-2">
                <Target className="w-4 h-4 text-rose-400" />
                <span>Risk Landscape</span>
                <span className="text-[10px] text-slate-500 font-normal ml-2">size = failures × centrality</span>
                <SampleNote caption={caption} />
            </h3>
            <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                    <ScatterChart margin={{ top: 10, right: 10, bottom: 20, left: 10 }}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                        <XAxis type="number" dataKey="centrality" name="Centrality" tick={{ fontSize: 10, fill: '#64748b' }}
                            label={{ value: '← Less Central | More Central →', position: 'bottom', offset: -5, style: { fontSize: 9, fill: '#475569' } }} />
                        <YAxis type="number" dataKey="failures" name="Failures" tick={{ fontSize: 10, fill: '#64748b' }}
                            label={{ value: 'Failure Count', angle: -90, position: 'left', style: { fontSize: 9, fill: '#475569' } }} />
                        <ZAxis type="number" dataKey="impact" range={[30, 200]} />
                        <Tooltip cursor={{ strokeDasharray: '3 3' }}
                            contentStyle={{ backgroundColor: '#0f172a', border: '1px solid #334155', borderRadius: '8px', fontSize: '11px' }}
                            formatter={(value, name) => [value, name === 'centrality' ? 'Centrality' : name === 'failures' ? 'Failures' : name]} />
                        <Scatter data={data} fill="#6366f1">
                            {data.map((entry, index) => (
                                <Cell key={entry.name} fill={CATEGORY_COLORS[index % CATEGORY_COLORS.length]} fillOpacity={0.7} />
                            ))}
                        </Scatter>
                    </ScatterChart>
                </ResponsiveContainer>
            </div>
            <div className="flex flex-wrap gap-2 mt-3">
                {data.slice(0, 6).map((d, i) => (
                    <span key={d.name} className="flex items-center space-x-1 text-[10px] text-slate-400">
                        <span className="w-2 h-2 rounded-full shrink-0" style={{ backgroundColor: CATEGORY_COLORS[i] }} />
                        <span>{d.name}</span>
                    </span>
                ))}
            </div>
        </div>
    );
}

function MTBFTrendChart({ categorized, windowSize = 20, caption }: { categorized: CategorizedFailure[]; windowSize?: number; caption: string | null }) {
    const data = useMemo(() => computeMTBFOverTime(categorized, windowSize), [categorized, windowSize]);
    if (data.length < 2) {
        return (
            <div className="p-6 rounded-2xl bg-slate-900/50 border border-slate-800/50 backdrop-blur-xl flex items-center justify-center h-64">
                <p className="text-xs text-slate-500">Need more data for MTBF trend (at least {Math.ceil(windowSize * 1.5)} failures).</p>
            </div>
        );
    }
    return (
        <div className="p-6 rounded-2xl bg-slate-900/50 border border-slate-800/50 backdrop-blur-xl">
            <h3 className="text-sm font-semibold text-white mb-4 flex items-center space-x-2">
                <Activity className="w-4 h-4 text-emerald-400" />
                <span>MTBF Trend</span>
                <span className="text-[10px] text-slate-500 font-normal">rolling window of {windowSize} failures</span>
                <SampleNote caption={caption} />
            </h3>
            <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                    <ComposedChart data={data} margin={{ top: 5, right: 5, bottom: 5, left: 5 }}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                        <XAxis dataKey="hour" tick={{ fontSize: 10, fill: '#64748b' }} label={{ value: 'Hours', position: 'bottom', style: { fontSize: 9, fill: '#475569' } }} />
                        <YAxis yAxisId="left" tick={{ fontSize: 10, fill: '#64748b' }} label={{ value: 'MTBF (h)', angle: -90, position: 'left', style: { fontSize: 9, fill: '#475569' } }} />
                        <Tooltip contentStyle={{ backgroundColor: '#0f172a', border: '1px solid #334155', borderRadius: '8px', fontSize: '11px' }} />
                        <Area yAxisId="left" type="monotone" dataKey="mtbf" stroke="#10b981" fill="#10b981" fillOpacity={0.15} strokeWidth={2} name="MTBF (hours)" />
                    </ComposedChart>
                </ResponsiveContainer>
            </div>
        </div>
    );
}

function FailureHeatmap({ categorized, caption }: { categorized: CategorizedFailure[]; caption: string | null }) {
    const { grid, maxVal, total } = useMemo(() => buildHeatmapData(categorized), [categorized]);
    if (total === 0) {
        return (
            <div className="p-6 rounded-2xl bg-slate-900/50 border border-slate-800/50 backdrop-blur-xl flex items-center justify-center h-64">
                <p className="text-xs text-slate-500">No timestamp data available for heatmap.</p>
            </div>
        );
    }
    const intensity = (val: number) => {
        if (val === 0) return 'bg-slate-900/80';
        const pct = val / maxVal;
        if (pct < 0.2) return 'bg-blue-950/60';
        if (pct < 0.4) return 'bg-blue-900/70';
        if (pct < 0.6) return 'bg-blue-700/80';
        if (pct < 0.8) return 'bg-orange-600/80';
        return 'bg-red-600/90';
    };

    return (
        <div className="p-6 rounded-2xl bg-slate-900/50 border border-slate-800/50 backdrop-blur-xl">
            <h3 className="text-sm font-semibold text-white mb-4 flex items-center space-x-2">
                <CalendarClock className="w-4 h-4 text-amber-400" />
                <span>Failure Heatmap</span>
                <span className="text-[10px] text-slate-500 font-normal">day of week × hour of day, your local time</span>
                <SampleNote caption={caption} />
                <span className="text-[10px] text-slate-600 ml-auto">{total} events</span>
            </h3>
            <div className="overflow-x-auto">
                <table className="w-full border-collapse">
                    <thead>
                        <tr>
                            <th className="text-[9px] text-slate-500 w-10"></th>
                            {HOUR_LABELS.map((h, i) => (
                                <th key={i} className="text-[8px] text-slate-500 font-normal px-0.5">
                                    {i % 6 === 0 ? h : ''}
                                </th>
                            ))}
                        </tr>
                    </thead>
                    <tbody>
                        {grid.map((row, dayIdx) => (
                            <tr key={dayIdx}>
                                <td className="text-[9px] text-slate-400 font-medium pr-2 text-right">{DAY_LABELS[dayIdx]}</td>
                                {row.map((val, hourIdx) => (
                                    <td key={hourIdx} className="p-0.5">
                                        <div className={`w-full aspect-square rounded-sm ${intensity(val)} flex items-center justify-center`}
                                            title={`${DAY_LABELS[dayIdx]} ${hourIdx}:00 — ${val} failures`}>
                                            {val > maxVal * 0.5 && (
                                                <span className="text-[7px] text-white/80 font-mono">{val}</span>
                                            )}
                                        </div>
                                    </td>
                                ))}
                            </tr>
                        ))}
                    </tbody>
                </table>
            </div>
            <div className="flex items-center justify-end space-x-2 mt-3">
                <span className="text-[9px] text-slate-500">Low</span>
                <div className="flex space-x-0.5">
                    {[0, 0.2, 0.4, 0.6, 0.8].map((pct, i) => (
                        <div key={i} className={`w-3 h-3 rounded-sm ${intensity(Math.round(pct * maxVal))}`} />
                    ))}
                </div>
                <span className="text-[9px] text-slate-500">High</span>
            </div>
        </div>
    );
}


// ── Main Dashboard ──────────────────────────────────────────────────────────

export default function Dashboard({ data }: { data: AnalysisResults }) {
    // `models` is empty when no model converged; the KPIs/charts that don't need one still render.
    const bestModel = data.models.length > 0
        ? data.models.reduce((prev, curr) => prev.aic < curr.aic ? prev : curr)
        : null;
    const categoryData = useMemo(() => buildCategoryCounts(data.categorized_failures), [data.categorized_failures]);
    const recentFailures = useMemo(() => data.categorized_failures.slice(-50).reverse(), [data.categorized_failures]);
    const caption = sampleCaption(data.categorized_failures.length, data.categorized_total);
    const { total_failures: total, duration_hours: hours } = data.summary;
    const expected = bestModel?.expected_failures;

    return (
        <div className="space-y-8 animate-in fade-in slide-in-from-bottom-4 duration-700">
            {/* ── Top Bar: Forecast horizon + Actions ────────────────────── */}
            <div className="p-6 rounded-2xl bg-gradient-to-r from-blue-600/10 to-indigo-600/5 border border-blue-500/20 backdrop-blur-xl flex flex-col md:flex-row items-center justify-between gap-6">
                <div className="flex items-center space-x-4">
                    <div className="p-3 rounded-xl bg-blue-500/20"><Clock className="w-6 h-6 text-blue-400" /></div>
                    <div>
                        <h3 className="text-white font-bold tracking-tight">Reliability Forecast</h3>
                        <p className="text-xs text-slate-400">
                            {data.future_hours !== undefined
                                ? `Projected ${data.future_hours}h into the future (set the horizon on the Sentry page before running).`
                                : 'Forecast horizon not recorded for this run.'}
                        </p>
                    </div>
                </div>
                <button onClick={() => window.print()}
                    className="flex items-center space-x-2 px-6 py-2.5 rounded-xl bg-white text-slate-900 font-bold text-xs hover:bg-slate-200 transition-all shadow-lg">
                    <FileText className="w-4 h-4" />
                    <span>Print Report</span>
                </button>
            </div>

            {data.truncated && (
                <div role="note" className="p-4 rounded-xl bg-amber-500/10 border border-amber-500/20 flex items-start space-x-3">
                    <AlertTriangle className="w-4 h-4 text-amber-400 mt-0.5 shrink-0" />
                    <p className="text-sm text-amber-200">
                        Sentry&apos;s event cap was hit, so only the most recent part of the period was analysed.
                    </p>
                </div>
            )}

            <AnalysisWarnings warnings={data.warnings} ignored={data.ignored} skipTruncated={!!data.truncated} />

            {!bestModel && (
                <div role="status" className="p-4 rounded-xl bg-rose-500/10 border border-rose-500/20 flex items-start space-x-3">
                    <AlertTriangle className="w-4 h-4 text-rose-400 mt-0.5 shrink-0" />
                    <p className="text-sm text-rose-200">
                        No model could be fitted to this data. Failure counts, categories and timing below are still valid;
                        model-based predictions are unavailable.
                    </p>
                </div>
            )}

            {/* ── KPI Row ────────────────────────────────────────────────── */}
            <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
                <KPICard title="Total Failures" value={data.summary.total_failures.toString()}
                    icon={<AlertTriangle className="text-amber-500 w-4 h-4" />}
                    description="Incidents logged" tooltip="Failure events in the analysed period, without ignored ones." />
                <KPICard title="MTBF" value={total > 1 && hours > 0 ? short(hours / total) + 'h' : 'N/A'}
                    icon={<Activity className="text-blue-500 w-4 h-4" />}
                    description="Mean time between failures" tooltip="Average hours between failures. Higher = more reliable." />
                <KPICard title="Expected Failures" value={expected !== undefined ? Math.round(expected).toString() : 'N/A'}
                    icon={<TrendingDown className="text-rose-500 w-4 h-4" />}
                    description={data.future_hours ? `In the next ${data.future_hours}h` : 'In the forecast period'} tooltip="Failures the best model expects in the forecast period if nothing changes." />
                <KPICard title="Best Model" value={bestModel ? bestModel.name.split('-')[0] : 'None'}
                    icon={<CheckCircle className="text-emerald-500 w-4 h-4" />}
                    description={bestModel ? `AIC: ${bestModel.aic.toFixed(1)}` : 'No model fitted'} tooltip="AIC measures fit quality. Lower is better." />
                <KPICard title="Failure Rate" value={hours > 0 ? short(total / hours) + '/h' : 'N/A'}
                    icon={<Zap className="text-purple-500 w-4 h-4" />}
                    description="Failures per hour" tooltip="Failures divided by the hours observed." />
            </div>

            <TopIssues issues={data.top_issues} />

            {/* ── Project Breakdown (Sentry multi-project) ─────────────────── */}
            {data.projects && Object.keys(data.projects).length > 0 && (
                <div className="p-6 rounded-2xl bg-slate-900/50 border border-slate-800/50 backdrop-blur-xl">
                    <h3 className="text-sm font-semibold text-white mb-4 flex items-center space-x-2">
                        <span>Project Breakdown</span>
                        <span className="text-[10px] text-slate-500 font-normal">failure events per project</span>
                    </h3>
                    <div className="space-y-2">
                        {Object.entries(data.projects).slice(0, 12).map(([name, count], i) => {
                            const max = Math.max(...Object.values(data.projects ?? {})) || 1;
                            const pct = (count / max) * 100;
                            return (
                                <div key={name} className="flex items-center space-x-3">
                                    <span className="text-xs text-slate-300 w-40 truncate flex-shrink-0">{name}</span>
                                    <div className="flex-1 h-5 bg-slate-800/40 rounded-md overflow-hidden">
                                        <div className="h-full rounded-md transition-all" style={{
                                            width: `${pct}%`,
                                            backgroundColor: CATEGORY_COLORS[i % CATEGORY_COLORS.length],
                                            opacity: 0.75,
                                        }} />
                                    </div>
                                    <span className="text-xs font-mono text-slate-400 w-12 text-right flex-shrink-0">{count}</span>
                                </div>
                            );
                        })}
                    </div>
                </div>
            )}

            {/* ── Main Charts Row ────────────────────────────────────────── */}
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                {/* Reliability Growth — PNG fallback or Recharts area */}
                <div className="lg:col-span-2 p-6 rounded-2xl bg-slate-900/50 border border-slate-800/50 backdrop-blur-xl">
                    <h3 className="text-sm font-semibold text-white mb-4">Reliability Growth Projection</h3>
                    {data.plots.reliability ? (
                        <img src={`data:image/png;base64,${data.plots.reliability}`} alt="Reliability growth"
                            className="w-full h-auto rounded-lg" />
                    ) : (
                        <div className="h-64 flex items-center justify-center">
                            <p className="text-xs text-slate-500">Chart unavailable.</p>
                        </div>
                    )}
                </div>

                {/* Model Comparison + Graph Insights */}
                <div className="space-y-4">
                    <div className="p-5 rounded-2xl bg-slate-900/50 border border-slate-800/50 backdrop-blur-xl">
                        <h3 className="text-sm font-semibold text-white mb-3">Model Comparison</h3>
                        {data.models.length === 0 && (
                            <p className="text-xs text-slate-500">No model could be fitted to this data.</p>
                        )}
                        {data.models.map(model => (
                            <div key={model.id} className="flex items-center justify-between p-2.5 rounded-lg mb-2 bg-slate-800/20 border border-slate-700/20">
                                <div className="flex items-center space-x-2">
                                    <span className="text-xs font-medium text-slate-300">{model.name}</span>
                                    {model.id === bestModel?.id && (
                                        <span className="text-[9px] font-bold text-emerald-500 uppercase bg-emerald-500/10 px-1.5 py-0.5 rounded">Best</span>
                                    )}
                                </div>
                                <div className="text-right">
                                    <span className="text-xs font-mono text-white block">AIC {model.aic.toFixed(1)}</span>
                                </div>
                            </div>
                        ))}
                    </div>
                    <GraphInsightCard graphReport={data.graph_report} />
                </div>
            </div>

            {data.graph_report?.graph_json && data.graph_report.graph_json.nodes.length > 0 && (
                <FailureNetworkGraph graphReport={data.graph_report} palette={CATEGORY_COLORS} />
            )}

            {/* ── Category Charts Row ─────────────────────────────────────── */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                {/* Category Breakdown — Recharts interactive bar */}
                <div className="p-6 rounded-2xl bg-slate-900/50 border border-slate-800/50 backdrop-blur-xl">
                    <h3 className="text-sm font-semibold text-white mb-4 flex items-center space-x-2">
                        <span>Failure Categories</span>
                        <SampleNote caption={caption} />
                    </h3>
                    <div className="h-72">
                        <ResponsiveContainer width="100%" height="100%">
                            <BarChart data={categoryData.slice(0, 10)} layout="vertical" margin={{ top: 0, right: 20, bottom: 0, left: 80 }}>
                                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" horizontal={false} />
                                <XAxis type="number" tick={{ fontSize: 10, fill: '#64748b' }} />
                                <YAxis type="category" dataKey="name" tick={{ fontSize: 10, fill: '#94a3b8' }} width={80} />
                                <Tooltip contentStyle={{ backgroundColor: '#0f172a', border: '1px solid #334155', borderRadius: '8px', fontSize: '11px' }} />
                                <Bar dataKey="value" name="Failures" radius={[0, 4, 4, 0]}>
                                    {categoryData.slice(0, 10).map((_, i) => (
                                        <Cell key={i} fill={CATEGORY_COLORS[i % CATEGORY_COLORS.length]} fillOpacity={0.8} />
                                    ))}
                                </Bar>
                            </BarChart>
                        </ResponsiveContainer>
                    </div>
                </div>

                {/* Intensity / Category plot PNG */}
                <div className="p-6 rounded-2xl bg-slate-900/50 border border-slate-800/50 backdrop-blur-xl">
                    <h3 className="text-sm font-semibold text-white mb-4">Failure Intensity & Categories</h3>
                    {data.plots.intensity ? (
                        <img src={`data:image/png;base64,${data.plots.intensity}`} alt="Intensity plot"
                            className="w-full h-auto rounded-lg" />
                    ) : (
                        <div className="h-64 flex items-center justify-center">
                            <p className="text-xs text-slate-500">Intensity chart unavailable.</p>
                        </div>
                    )}
                </div>
            </div>

            {/* ── MTBF Trend + Risk Bubble ────────────────────────────────── */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                {/* Window is based on the events actually received (the API sends at most the last 100). */}
                <MTBFTrendChart categorized={data.categorized_failures} caption={caption}
                    windowSize={Math.max(10, Math.floor(data.categorized_failures.length / 10))} />
                <RiskBubbleChart categorized={data.categorized_failures} graphReport={data.graph_report} caption={caption} />
            </div>

            {/* ── Failure Heatmap ─────────────────────────────────────────── */}
            <FailureHeatmap categorized={data.categorized_failures} caption={caption} />

            {/* ── Category PNG + Recent Failures ──────────────────────────── */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                {data.plots.categories && (
                    <div className="p-6 rounded-2xl bg-slate-900/50 border border-slate-800/50 backdrop-blur-xl">
                        <h3 className="text-sm font-semibold text-white mb-4">Fault Taxonomy (Detailed)</h3>
                        <img src={`data:image/png;base64,${data.plots.categories}`} alt="Category breakdown"
                            className="w-full h-auto rounded-lg" />
                    </div>
                )}
                <div className="p-6 rounded-2xl bg-slate-900/50 border border-slate-800/50 backdrop-blur-xl overflow-hidden">
                    <h3 className="text-sm font-semibold text-white mb-4 flex items-center space-x-2">
                        <span>Recent Failure Events</span>
                        <span className="text-[10px] text-slate-500 font-normal">newest first</span>
                    </h3>
                    <div className="space-y-2 max-h-[320px] overflow-y-auto pr-1">
                        {recentFailures.map((fail, i) => (
                            <div key={i} className="flex items-center p-2.5 rounded-lg bg-slate-800/20 border border-slate-700/20 text-xs hover:bg-slate-800/40 transition-colors">
                                <span className="text-slate-500 mr-3 font-mono text-[10px] w-12">{Number(fail[1]).toFixed(2)}h</span>
                                <span className="px-2 py-0.5 rounded-full bg-slate-700/50 text-slate-400 mr-3 font-medium truncate max-w-[90px] text-[10px]">{fail[2]}</span>
                                <span className="text-slate-300 truncate flex-1 text-[11px]">{fail[3]}</span>
                            </div>
                        ))}
                    </div>
                </div>
            </div>
        </div>
    );
}
