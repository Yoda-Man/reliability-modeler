'use client';

import React from 'react';
import { Book, Layout, PlayCircle, Settings, Terminal } from 'lucide-react';

export default function UserManualView() {
    return (
        <div className="max-w-4xl animate-in fade-in slide-in-from-bottom-4 duration-700 pb-20">
            <div className="flex items-center space-x-4 mb-8">
                <div className="w-12 h-12 rounded-2xl bg-blue-600/10 flex items-center justify-center">
                    <Book className="text-blue-500 w-6 h-6" />
                </div>
                <div>
                    <h2 className="text-3xl font-bold text-white tracking-tight">System User Manual</h2>
                    <p className="text-slate-400 text-sm">The essentials. The full guide is USER_MANUAL.md in the project repository.</p>
                </div>
            </div>

            <div className="space-y-10">
                <ManualSection
                    icon={<PlayCircle className="text-blue-500" />}
                    title="Getting Started"
                    description="Run your first analysis."
                >
                    <ol className="space-y-4">
                        <li className="flex items-start bg-slate-900/40 p-4 rounded-xl border border-slate-800">
                            <span className="w-6 h-6 rounded-full bg-blue-500/20 text-blue-400 flex items-center justify-center text-xs font-bold mr-4 shrink-0">1</span>
                            <p className="text-sm text-slate-300 leading-relaxed">Open the <strong>Sentry</strong> tab from the sidebar.</p>
                        </li>
                        <li className="flex items-start bg-slate-900/40 p-4 rounded-xl border border-slate-800">
                            <span className="w-6 h-6 rounded-full bg-blue-500/20 text-blue-400 flex items-center justify-center text-xs font-bold mr-4 shrink-0">2</span>
                            <p className="text-sm text-slate-300 leading-relaxed">Connect a Sentry token once under <strong>Sentry Connection</strong>, then pick your <strong>organization</strong> and a <strong>project</strong> from the lists (or enable &quot;Analyze all projects&quot;).</p>
                        </li>
                        <li className="flex items-start bg-slate-900/40 p-4 rounded-xl border border-slate-800">
                            <span className="w-6 h-6 rounded-full bg-blue-500/20 text-blue-400 flex items-center justify-center text-xs font-bold mr-4 shrink-0">3</span>
                            <p className="text-sm text-slate-300 leading-relaxed">The engine pulls failure events from Sentry, sorts them into categories and fits the <strong>GO</strong> and <strong>MO</strong> models. This takes seconds for one project and up to about four minutes for a large organization.</p>
                        </li>
                    </ol>
                </ManualSection>

                <ManualSection
                    icon={<Layout className="text-emerald-500" />}
                    title="Dashboard Components"
                    description="Understanding the management KPIs."
                >
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                        <InfoCard title="MTBF" text="Mean Time Between Failures. Higher is better." />
                        <InfoCard title="Expected Failures" text="How many failures the best model expects in the forecast period if nothing changes. N/A when no model fits the data." />
                        <InfoCard title="AIC" text="A score for how well a model fits. The model with the lowest AIC is marked as best." />
                        <InfoCard title="Top Issues & Warnings" text="Top Issues lists the Sentry bugs with the most events (fix these first, with a link to each issue). Amber notes flag results to read with care, e.g. one issue dominating or events dropped by an Ignore taxonomy line." />
                        <InfoCard title="Intensity" text="Failures per hour over time. A falling curve means reliability is improving." />
                    </div>
                </ManualSection>

                <ManualSection
                    icon={<Settings className="text-rose-500" />}
                    title="Advanced Configuration"
                    description="Control how failures are sorted and models are fitted."
                >
                    <div className="p-6 rounded-2xl bg-slate-900/30 border border-slate-800 space-y-6">
                        <div>
                            <h4 className="text-white font-medium mb-2 flex items-center">
                                <Terminal className="w-4 h-4 mr-2 text-slate-500" />
                                Fault Taxonomy Editor
                            </h4>
                            <p className="text-xs text-slate-400 leading-relaxed">
                                In the <strong>Configurations</strong> tab, use the live editor to map keywords to categories.
                                Format: <code className="text-blue-400">CategoryName [keyword1, keyword2]</code>.
                                Changes apply to the next analysis; earlier results stay as they are.
                            </p>
                        </div>
                        <div>
                            <h4 className="text-white font-medium mb-2 flex items-center">
                                <Settings className="w-4 h-4 mr-2 text-slate-500" />
                                Engine Solvers
                            </h4>
                            <p className="text-xs text-slate-400 leading-relaxed">
                                The solver and tolerance apply to the <strong>Musa-Okumoto</strong> model. Keep the default
                                (<strong>L-BFGS-B</strong>) unless that model is missing where you expect it; then try <strong>Nelder-Mead</strong>.
                            </p>
                        </div>
                    </div>
                </ManualSection>
            </div>
        </div>
    );
}

function ManualSection({ icon, title, description, children }: { icon: React.ReactNode, title: string, description: string, children: React.ReactNode }) {
    return (
        <section>
            <div className="flex items-center space-x-3 mb-2">
                {icon}
                <h3 className="text-xl font-semibold text-white tracking-tight">{title}</h3>
            </div>
            <p className="text-sm text-slate-500 mb-6">{description}</p>
            {children}
        </section>
    );
}

function InfoCard({ title, text }: { title: string, text: string }) {
    return (
        <div className="p-4 rounded-xl bg-slate-900/30 border border-slate-800/50">
            <h4 className="text-xs font-bold text-blue-400 uppercase tracking-widest mb-1">{title}</h4>
            <p className="text-xs text-slate-400 leading-relaxed">{text}</p>
        </div>
    );
}
