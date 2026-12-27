'use client';

import React, { useState, useEffect } from 'react';
import {
  Database,
  Sparkles,
  RefreshCw,
  Play,
  Layers,
  Cpu,
  CheckCircle2,
  AlertCircle,
  Clock,
  ArrowRight,
  ShieldCheck,
  RotateCcw,
  Pause,
  ListRestart,
  Activity,
} from 'lucide-react';
import { api } from '@/lib/api-client';
import { CatalogueStats } from '@/lib/types';

export default function AdminCataloguePage() {
  const [stats, setStats] = useState<CatalogueStats | null>(null);
  const [jobs, setJobs] = useState<any[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [actionLoading, setActionLoading] = useState(false);
  const [notification, setNotification] = useState<{ text: string; type: 'success' | 'error' | 'info' } | null>(null);

  const loadDashboard = async () => {
    try {
      const [statsRes, jobsRes] = await Promise.all([
        api.getIngestionStats(),
        api.getIngestionJobs(15),
      ]);
      setStats(statsRes);
      setJobs(jobsRes);
    } catch (err) {
      console.error('Failed to load ingestion stats', err);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadDashboard();
  }, []);

  // Polling interval when active jobs exist
  useEffect(() => {
    if (!stats || stats.active_jobs_count === 0) return;
    const interval = setInterval(() => {
      loadDashboard();
    }, 3500);
    return () => clearInterval(interval);
  }, [stats?.active_jobs_count]);

  const handleStartFullImport = async () => {
    setActionLoading(true);
    setNotification(null);
    try {
      const res = await api.startDiscoveryImport();
      setNotification({
        text: `Full Steam Discovery launched in background! Job ID: ${res.id.slice(0, 8)} | Cursor: ${res.last_cursor || '0'}`,
        type: 'success',
      });
      await loadDashboard();
    } catch (err: any) {
      setNotification({ text: `Discovery launch failed: ${err.message}`, type: 'error' });
    } finally {
      setActionLoading(false);
    }
  };

  const handleResumeImport = async () => {
    setActionLoading(true);
    setNotification(null);
    try {
      const res = await api.resumeDiscoveryImport();
      setNotification({
        text: `Import resumed from checkpoint cursor: ${res.last_cursor || 'initial'}`,
        type: 'success',
      });
      await loadDashboard();
    } catch (err: any) {
      setNotification({ text: `Resume failed: ${err.message}`, type: 'error' });
    } finally {
      setActionLoading(false);
    }
  };

  const handlePauseJobs = async () => {
    setActionLoading(true);
    setNotification(null);
    try {
      const res = await api.pauseImportJobs();
      setNotification({ text: res.message, type: 'info' });
      await loadDashboard();
    } catch (err: any) {
      setNotification({ text: `Pause failed: ${err.message}`, type: 'error' });
    } finally {
      setActionLoading(false);
    }
  };

  const handleRetryFailed = async () => {
    setActionLoading(true);
    setNotification(null);
    try {
      const res = await api.retryFailedGames();
      setNotification({ text: res.message, type: 'success' });
      await loadDashboard();
    } catch (err: any) {
      setNotification({ text: `Retry queue failed: ${err.message}`, type: 'error' });
    } finally {
      setActionLoading(false);
    }
  };

  const handleBatchEnrich = async () => {
    setActionLoading(true);
    setNotification(null);
    try {
      const res = await api.enrichPendingBatch(50);
      setNotification({
        text: `Batch enrichment processed ${res.total_processed} games (${res.enriched} ready, ${res.failed} failed/deferred)`,
        type: 'success',
      });
      await loadDashboard();
    } catch (err: any) {
      setNotification({ text: `Enrichment failed: ${err.message}`, type: 'error' });
    } finally {
      setActionLoading(false);
    }
  };

  const handleRefreshCatalogue = async () => {
    setActionLoading(true);
    setNotification(null);
    try {
      const res = await api.refreshCatalogue();
      setNotification({
        text: `Incremental synchronization queued! Job ID: ${res.id.slice(0, 8)}`,
        type: 'success',
      });
      await loadDashboard();
    } catch (err: any) {
      setNotification({ text: `Catalogue refresh failed: ${err.message}`, type: 'error' });
    } finally {
      setActionLoading(false);
    }
  };

  const handleRebuildVectors = async () => {
    setActionLoading(true);
    setNotification(null);
    try {
      const res = await api.rebuildFeatureVectors();
      setNotification({
        text: `Recomputed deterministic 11-D vectors for ${res.rebuilt_count} games!`,
        type: 'success',
      });
      await loadDashboard();
    } catch (err: any) {
      setNotification({ text: `Vector rebuild failed: ${err.message}`, type: 'error' });
    } finally {
      setActionLoading(false);
    }
  };

  if (isLoading) {
    return (
      <div className="min-h-screen flex flex-col items-center justify-center gap-3">
        <RefreshCw className="w-8 h-8 text-indigo-400 animate-spin" />
        <p className="text-xs text-zinc-400">Loading catalogue ingestion metrics...</p>
      </div>
    );
  }

  const latestJob = stats?.latest_job;

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-10 flex flex-col gap-8">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="inline-flex items-center gap-2 text-xs font-semibold text-indigo-400 mb-1">
            <Database className="w-3.5 h-3.5" />
            <span>Automated Ingestion Control Center</span>
          </div>
          <h1 className="text-3xl font-black text-white tracking-tight">
            Full Catalogue Ingestion Engine
          </h1>
          <p className="text-xs sm:text-sm text-zinc-400 mt-1">
            Resumable full-catalogue discovery (Phase 1) decoupled from asynchronous metadata enrichment (Phase 2), media assets (Phase 3), and 11-D vectors (Phase 4).
          </p>
        </div>

        <button
          type="button"
          onClick={loadDashboard}
          disabled={actionLoading}
          className="self-start md:self-auto px-4 py-2 rounded-xl bg-card border border-border/80 hover:border-indigo-500/40 text-xs font-semibold text-zinc-300 hover:text-white flex items-center gap-2 transition-colors"
        >
          <RefreshCw className={`w-3.5 h-3.5 text-indigo-400 ${actionLoading ? 'animate-spin' : ''}`} />
          <span>Refresh Database Counts</span>
        </button>
      </div>

      {/* Notification Banner */}
      {notification && (
        <div
          className={`p-4 rounded-2xl text-xs font-semibold flex items-center gap-2 animate-in fade-in ${
            notification.type === 'success'
              ? 'bg-emerald-500/10 border border-emerald-500/30 text-emerald-300'
              : notification.type === 'error'
              ? 'bg-rose-500/10 border border-rose-500/30 text-rose-300'
              : 'bg-indigo-500/10 border border-indigo-500/30 text-indigo-300'
          }`}
        >
          {notification.type === 'success' ? (
            <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
          ) : (
            <AlertCircle className="w-4 h-4 text-amber-400 shrink-0" />
          )}
          <span>{notification.text}</span>
        </div>
      )}

      {/* Top Real Database Metric Cards */}
      {stats && (
        <div className="flex flex-col gap-4">
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-4">
            <div className="p-4 rounded-2xl bg-card border border-border/80 flex flex-col gap-1">
              <span className="text-[11px] font-semibold text-zinc-400 uppercase tracking-wider">Games</span>
              <span className="text-2xl font-black text-white">{stats.total_games.toLocaleString()}</span>
              <span className="text-[10px] text-zinc-500">Real Database Records</span>
            </div>

            <div className="p-4 rounded-2xl bg-card border border-border/80 flex flex-col gap-1">
              <span className="text-[11px] font-semibold text-indigo-400 uppercase tracking-wider">Metadata Complete</span>
              <span className="text-2xl font-black text-indigo-300">{stats.metadata_complete.toLocaleString()}</span>
              <span className="text-[10px] text-zinc-500">Verified Story & Attributes</span>
            </div>

            <div className="p-4 rounded-2xl bg-card border border-border/80 flex flex-col gap-1">
              <span className="text-[11px] font-semibold text-cyan-400 uppercase tracking-wider">Media Complete</span>
              <span className="text-2xl font-black text-cyan-300">{stats.media_complete.toLocaleString()}</span>
              <span className="text-[10px] text-zinc-500">Authentic 1080p Screenshots</span>
            </div>

            <div className="p-4 rounded-2xl bg-card border border-border/80 flex flex-col gap-1">
              <span className="text-[11px] font-semibold text-emerald-400 uppercase tracking-wider">Feature Vectors Complete</span>
              <span className="text-2xl font-black text-emerald-300">{stats.vector_complete.toLocaleString()}</span>
              <span className="text-[10px] text-zinc-500">11-D Calibrated Vectors</span>
            </div>

            <div className="p-4 rounded-2xl bg-card border border-border/80 flex flex-col gap-1">
              <span className="text-[11px] font-semibold text-amber-400 uppercase tracking-wider">Needs Enrichment</span>
              <span className="text-2xl font-black text-amber-300">
                {(stats.needs_enrichment ?? stats.pending_enrichment).toLocaleString()}
              </span>
              <span className="text-[10px] text-zinc-500">Queued for Multi-Provider Sync</span>
            </div>
          </div>

          {/* Recommendation Engine KPIs (Strictly Real Data Only) */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
            <div className="p-4 rounded-2xl bg-gradient-to-br from-indigo-950/40 to-card border border-indigo-500/30 flex flex-col gap-1">
              <span className="text-[11px] font-semibold text-indigo-300 uppercase tracking-wider">Recommendation CTR</span>
              <span className="text-xl font-black text-white">
                {stats.recommendation_ctr != null ? `${stats.recommendation_ctr}%` : 'Not enough data'}
              </span>
              <span className="text-[10px] text-zinc-400">Click-Through Rate</span>
            </div>

            <div className="p-4 rounded-2xl bg-gradient-to-br from-indigo-950/40 to-card border border-indigo-500/30 flex flex-col gap-1">
              <span className="text-[11px] font-semibold text-indigo-300 uppercase tracking-wider">Wishlist Conversion</span>
              <span className="text-xl font-black text-emerald-400">
                {stats.wishlist_conversion != null ? `${stats.wishlist_conversion}%` : 'Not enough data'}
              </span>
              <span className="text-[10px] text-zinc-400">Recommendations Added to List</span>
            </div>

            <div className="p-4 rounded-2xl bg-gradient-to-br from-indigo-950/40 to-card border border-indigo-500/30 flex flex-col gap-1">
              <span className="text-[11px] font-semibold text-indigo-300 uppercase tracking-wider">Avg Match Score</span>
              <span className="text-xl font-black text-white">
                {stats.average_match_score != null ? `${stats.average_match_score}%` : 'Not enough data'}
              </span>
              <span className="text-[10px] text-zinc-400">Mean Taste Affinity</span>
            </div>

            <div className="p-4 rounded-2xl bg-gradient-to-br from-indigo-950/40 to-card border border-indigo-500/30 flex flex-col gap-1">
              <span className="text-[11px] font-semibold text-indigo-300 uppercase tracking-wider">Top Strategies</span>
              <span className="text-xs font-bold text-zinc-200 mt-1">
                {stats.top_strategies && Object.keys(stats.top_strategies).length > 0
                  ? Object.entries(stats.top_strategies)
                      .slice(0, 2)
                      .map(([strat, count]) => `${strat.replace(/_/g, ' ')} (${count})`)
                      .join(' • ')
                  : 'Not enough data'}
              </span>
              <span className="text-[10px] text-zinc-400">From verified recommendations</span>
            </div>
          </div>
        </div>
      )}

      {/* Control Actions Strip */}
      <div className="p-6 rounded-3xl bg-gradient-to-r from-indigo-950/50 via-card to-card border border-indigo-500/30 flex flex-col gap-4 shadow-2xl">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div>
            <h3 className="text-base font-bold text-white tracking-tight flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-indigo-400" />
              <span>Full Ingestion Pipeline Controls</span>
            </h3>
            <p className="text-xs text-zinc-400 mt-0.5">
              Execute full continuous discovery across the provider catalogue, manage checkpoints, or trigger async enrichment.
            </p>
          </div>
          {stats?.active_jobs_count ? (
            <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-indigo-500/20 text-indigo-300 border border-indigo-500/40 text-xs font-bold animate-pulse">
              <Activity className="w-3.5 h-3.5 text-indigo-400" />
              <span>{stats.active_jobs_count} Background Worker Active</span>
            </span>
          ) : null}
        </div>

        <div className="flex flex-wrap items-center gap-3 pt-2">
          {/* 1. START FULL IMPORT */}
          <button
            type="button"
            disabled={actionLoading}
            onClick={handleStartFullImport}
            className="px-4 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-bold text-xs shadow-glow transition-all disabled:opacity-50 flex items-center gap-2"
          >
            <Play className="w-3.5 h-3.5 fill-current" />
            <span>START FULL IMPORT</span>
          </button>

          {/* 2. RESUME IMPORT */}
          <button
            type="button"
            disabled={actionLoading}
            onClick={handleResumeImport}
            className="px-4 py-2.5 rounded-xl bg-emerald-600/20 hover:bg-emerald-600/30 border border-emerald-500/40 text-xs font-bold text-emerald-300 hover:text-white transition-colors flex items-center gap-2"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            <span>RESUME IMPORT</span>
          </button>

          {/* 3. PAUSE IMPORT */}
          <button
            type="button"
            disabled={actionLoading}
            onClick={handlePauseJobs}
            className="px-4 py-2.5 rounded-xl bg-card border border-border hover:bg-zinc-800 text-xs font-semibold text-zinc-200 hover:text-white transition-colors flex items-center gap-2"
          >
            <Pause className="w-3.5 h-3.5 text-amber-400" />
            <span>PAUSE IMPORT</span>
          </button>

          {/* 4. RETRY FAILED */}
          <button
            type="button"
            disabled={actionLoading}
            onClick={handleRetryFailed}
            className="px-4 py-2.5 rounded-xl bg-card border border-border hover:bg-zinc-800 text-xs font-semibold text-zinc-200 hover:text-white transition-colors flex items-center gap-2"
          >
            <ListRestart className="w-3.5 h-3.5 text-rose-400" />
            <span>RETRY FAILED</span>
          </button>

          {/* 5. ENRICH PENDING */}
          <button
            type="button"
            disabled={actionLoading}
            onClick={handleBatchEnrich}
            className="px-4 py-2.5 rounded-xl bg-card border border-border hover:bg-zinc-800 text-xs font-semibold text-zinc-200 hover:text-white transition-colors flex items-center gap-2"
          >
            <Layers className="w-3.5 h-3.5 text-cyan-400" />
            <span>ENRICH PENDING (50)</span>
          </button>

          {/* 6. REFRESH CATALOGUE */}
          <button
            type="button"
            disabled={actionLoading}
            onClick={handleRefreshCatalogue}
            className="px-4 py-2.5 rounded-xl bg-card border border-border hover:bg-zinc-800 text-xs font-semibold text-zinc-200 hover:text-white transition-colors flex items-center gap-2"
          >
            <RefreshCw className="w-3.5 h-3.5 text-purple-400" />
            <span>REFRESH CATALOGUE</span>
          </button>

          {/* Helper: Rebuild Vectors */}
          <button
            type="button"
            disabled={actionLoading}
            onClick={handleRebuildVectors}
            className="px-3.5 py-2.5 rounded-xl bg-zinc-900 border border-border/80 hover:bg-zinc-800 text-xs font-medium text-zinc-400 hover:text-zinc-200 transition-colors flex items-center gap-2 ml-auto"
          >
            <Cpu className="w-3.5 h-3.5 text-zinc-500" />
            <span>Recalculate 11D Vectors</span>
          </button>
        </div>
      </div>

      {/* Live Import Job Status Banner */}
      {latestJob && (
        <div className="p-6 rounded-3xl bg-card border border-border/80 shadow-xl flex flex-col gap-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <span className="w-2.5 h-2.5 rounded-full bg-indigo-400 animate-ping" />
              <h3 className="text-sm font-bold text-white">Live Ingestion State</h3>
            </div>
            <span
              className={`px-2.5 py-1 rounded-full text-[11px] font-bold uppercase ${
                latestJob.status === 'running'
                  ? 'bg-indigo-500/20 text-indigo-300 border border-indigo-500/40'
                  : latestJob.status === 'completed'
                  ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/40'
                  : 'bg-zinc-800 text-zinc-400'
              }`}
            >
              {latestJob.status}
            </span>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 text-xs pt-1">
            <div>
              <span className="text-zinc-500 text-[11px]">Active Provider:</span>
              <p className="font-bold text-white uppercase">{latestJob.provider}</p>
            </div>
            <div>
              <span className="text-zinc-500 text-[11px]">Current Checkpoint Cursor:</span>
              <p className="font-mono font-bold text-indigo-300">{latestJob.last_cursor || 'None'}</p>
            </div>
            <div>
              <span className="text-zinc-500 text-[11px]">Total Stream Processed:</span>
              <p className="font-bold text-white">{(latestJob.processed_count || 0).toLocaleString()} apps</p>
            </div>
            <div>
              <span className="text-zinc-500 text-[11px]">Discovery Rate:</span>
              <p className="font-bold text-emerald-400">
                {latestJob.metadata_stats?.discovery_rate_per_min || 0} games/min
              </p>
            </div>
          </div>
        </div>
      )}

      {/* Jobs History Table */}
      <div className="p-6 sm:p-8 rounded-3xl bg-card border border-border/80 shadow-xl flex flex-col gap-4">
        <h3 className="text-base font-bold text-white tracking-tight">
          Ingestion Jobs & Checkpoint Ledger
        </h3>

        {jobs.length === 0 ? (
          <div className="p-8 text-center text-xs text-zinc-500">
            No ingestion jobs recorded yet. Click "START FULL IMPORT" above to begin.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-border/60 text-zinc-400 font-semibold">
                <tr>
                  <th className="pb-3">Job ID</th>
                  <th className="pb-3">Provider</th>
                  <th className="pb-3">Type</th>
                  <th className="pb-3">Status</th>
                  <th className="pb-3">Processed</th>
                  <th className="pb-3">Imported</th>
                  <th className="pb-3">Checkpoint Cursor</th>
                  <th className="pb-3">Started</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/40 text-zinc-300">
                {jobs.map((j) => (
                  <tr key={j.id} className="hover:bg-zinc-900/40 transition-colors">
                    <td className="py-3 font-mono text-[11px] text-zinc-400">{j.id.slice(0, 8)}...</td>
                    <td className="py-3 uppercase font-bold text-indigo-400">{j.provider}</td>
                    <td className="py-3">{j.job_type}</td>
                    <td className="py-3">
                      <span
                        className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                          j.status === 'completed'
                            ? 'bg-emerald-500/15 text-emerald-300 border border-emerald-500/30'
                            : j.status === 'running'
                            ? 'bg-indigo-500/15 text-indigo-300 border border-indigo-500/30 animate-pulse'
                            : 'bg-zinc-800 text-zinc-400 border border-border'
                        }`}
                      >
                        {j.status}
                      </span>
                    </td>
                    <td className="py-3 font-mono">{j.processed_count}</td>
                    <td className="py-3 font-mono text-emerald-400 font-bold">{j.imported_count}</td>
                    <td className="py-3 font-mono text-zinc-400">{j.last_cursor || 'None'}</td>
                    <td className="py-3 text-zinc-400">
                      {j.started_at ? new Date(j.started_at).toLocaleTimeString() : 'N/A'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}

