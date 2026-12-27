'use client';

import React from 'react';
import { Shield, Lock, Eye, FileText, Database, Share2, KeyRound } from 'lucide-react';

export default function PrivacyPolicy() {
    return (
        <div className="max-w-4xl animate-in fade-in slide-in-from-bottom-4 duration-700 pb-20">
            <div className="flex items-center space-x-4 mb-8">
                <div className="w-12 h-12 rounded-2xl bg-blue-600/10 flex items-center justify-center">
                    <Shield className="text-blue-500 w-6 h-6" />
                </div>
                <div>
                    <h2 className="text-3xl font-bold text-white tracking-tight">Privacy Policy</h2>
                    <p className="text-slate-400 text-sm">Last updated: December 27, 2026</p>
                </div>
            </div>

            <div className="space-y-12">
                <section>
                    <div className="flex items-center space-x-3 mb-4 text-white font-semibold text-xl">
                        <Lock className="w-5 h-5 text-emerald-500" />
                        <h3>Data Sovereignty</h3>
                    </div>
                    <div className="p-6 rounded-2xl bg-slate-900/50 border border-slate-800 backdrop-blur-xl">
                        <p className="text-slate-300 leading-relaxed">
                            The Reliability Modeler is designed as a self-hosted, containerized application.
                            <span className="text-emerald-500 font-bold px-1">Results are stored only in your own Docker volumes.</span>
                            The application contacts only Sentry, to read events. If you connect an AI agent, the results and stack traces it asks for are sent to that agent and its provider.
                        </p>
                    </div>
                </section>

                <section>
                    <div className="flex items-center space-x-3 mb-4 text-white font-semibold text-xl">
                        <Database className="w-5 h-5 text-blue-500" />
                        <h3>Data Retention</h3>
                    </div>
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                        <div className="p-6 rounded-2xl bg-slate-900/30 border border-slate-800">
                            <h4 className="text-white font-medium mb-2 flex items-center">
                                <FileText className="w-4 h-4 mr-2 text-slate-500" />
                                Failure Events
                            </h4>
                            <p className="text-xs text-slate-400 leading-relaxed">
                                Failure events are pulled from Sentry on demand and stored in <code className="text-slate-500">/app/output/analyses</code> to power historical graph queries. Error titles are stored as Sentry returns them and may contain personal data. Everything is removed after 90 days, unless your administrator set another period (RETENTION_DAYS). For each analysis the IDs of a few sample events per category are kept (in <code className="text-slate-500">/app/output/samples</code>, pruned with the rest) so AI agents can request stack traces. Stack traces are fetched from Sentry on demand and never stored; local variables, request data and user details are never included.
                            </p>
                        </div>
                        <div className="p-6 rounded-2xl bg-slate-900/30 border border-slate-800">
                            <h4 className="text-white font-medium mb-2 flex items-center">
                                <Eye className="w-4 h-4 mr-2 text-slate-500" />
                                Analysis Logs
                            </h4>
                            <p className="text-xs text-slate-400 leading-relaxed">
                                Summaries of your analysis are stored in <code className="text-slate-500">/app/output/logs</code> for the Logs Archive and Trends pages. They are kept in the <code className="text-slate-500">output_data</code> Docker volume and removed after the same period.
                            </p>
                        </div>
                        <div className="p-6 rounded-2xl bg-slate-900/30 border border-slate-800">
                            <h4 className="text-white font-medium mb-2 flex items-center">
                                <KeyRound className="w-4 h-4 mr-2 text-slate-500" />
                                Sentry Token
                            </h4>
                            <p className="text-xs text-slate-400 leading-relaxed">
                                A token connected on the Sentry page is checked with Sentry, then stored only on this server in <code className="text-slate-500">/app/config/sentry_token</code> (readable by the app alone). It is never shown in the browser, logged or sent anywhere except Sentry. Remove it on the Sentry page at any time.
                            </p>
                        </div>
                    </div>
                </section>

                <section>
                    <div className="flex items-center space-x-3 mb-4 text-white font-semibold text-xl">
                        <Share2 className="w-5 h-5 text-rose-500" />
                        <h3>Third-Party Analytics</h3>
                    </div>
                    <div className="p-6 rounded-2xl bg-slate-900/50 border border-slate-800 backdrop-blur-xl border-l-rose-500/50">
                        <p className="text-slate-300 leading-relaxed italic">
                            &quot;We believe that engineering data is your most sensitive asset.&quot;
                        </p>
                        <p className="mt-4 text-sm text-slate-400 leading-relaxed">
                            The application contains zero telemetry, zero tracking cookies, and zero third-party analytics scripts (e.g., Google Analytics). The server logs requests on your own machine for troubleshooting.
                        </p>
                    </div>
                </section>

                <footer className="pt-8 border-t border-slate-800">
                    <p className="text-xs text-slate-500 text-center uppercase tracking-[0.2em] font-bold">
                        Self-hosted • No telemetry • Your data stays yours
                    </p>
                </footer>
            </div>
        </div>
    );
}
