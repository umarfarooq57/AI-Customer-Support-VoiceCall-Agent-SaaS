"use client";

import { useEffect, useState } from "react";
import {
  Users,
  CheckCircle,
  Clock,
  MessageSquare,
  TrendingUp,
  Sparkles,
  RefreshCw,
  Calendar,
  ArrowRight,
  ShieldCheck,
  Zap,
} from "lucide-react";

interface DailyVolumeItem {
  date: string;
  day: string;
  calls: number;
  leads: number;
}

interface ConversionFunnel {
  conversations: number;
  leads: number;
  qualified: number;
  booked: number;
  booking_conversion_rate: number;
  qualification_rate: number;
}

interface DashboardStats {
  total_calls: number;
  total_leads: number;
  qualified_leads: number;
  total_appointments?: number;
  trends?: {
    calls: string;
    leads: string;
    qualification: string;
    appointments: string;
  };
  daily_volume?: DailyVolumeItem[];
  funnel?: ConversionFunnel;
}

export default function DashboardOverview() {
  const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000/api/v1";
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [activeBarIndex, setActiveBarIndex] = useState<number | null>(null);

  const fetchStats = async (isManual = false) => {
    if (isManual) setRefreshing(true);
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 4000); // 4-second timeout protection
    try {
      const res = await fetch(`${API_BASE}/dashboard/stats`, {
        signal: controller.signal,
      });
      if (res.ok) {
        const data = await res.json();
        setStats(data);
      } else {
        console.warn("Dashboard stats returned non-200 status:", res.status);
      }
    } catch (error) {
      console.error("Dashboard stats request error:", error);
    } finally {
      clearTimeout(timeoutId);
      setLoading(false);
      if (isManual) setRefreshing(false);
    }
  };

  useEffect(() => {
    fetchStats();
  }, []);

  const metrics = [
    {
      name: "AI Conversations",
      value: stats?.total_calls ?? 0,
      icon: MessageSquare,
      trend: stats?.trends?.calls ?? "+0%",
      color: "text-blue-400",
      bg: "bg-blue-400/10",
      border: "border-blue-500/20",
      description: "Total voice & chat sessions",
    },
    {
      name: "Captured Leads",
      value: stats?.total_leads ?? 0,
      icon: Users,
      trend: stats?.trends?.leads ?? "+0%",
      color: "text-indigo-400",
      bg: "bg-indigo-400/10",
      border: "border-indigo-500/20",
      description: "Leads parsed by AI during call",
    },
    {
      name: "Qualified Leads",
      value: stats?.qualified_leads ?? 0,
      icon: CheckCircle,
      trend: stats?.trends?.qualification ?? "0%",
      color: "text-emerald-400",
      bg: "bg-emerald-400/10",
      border: "border-emerald-500/20",
      description: "Passed qualification criteria",
    },
    {
      name: "Booked Appointments",
      value: stats?.total_appointments ?? 0,
      icon: Clock,
      trend: stats?.trends?.appointments ?? "0%",
      color: "text-purple-400",
      bg: "bg-purple-400/10",
      border: "border-purple-500/20",
      description: "Synced to Calendar",
    },
  ];

  // Daily volume calculation
  const dailyData: DailyVolumeItem[] = (stats?.daily_volume && stats.daily_volume.length > 0)
    ? stats.daily_volume
    : [
        { date: "Day 1", day: "Mon", calls: 0, leads: 0 },
        { date: "Day 2", day: "Tue", calls: 0, leads: 0 },
        { date: "Day 3", day: "Wed", calls: 0, leads: 0 },
        { date: "Day 4", day: "Thu", calls: 0, leads: 0 },
        { date: "Day 5", day: "Fri", calls: 0, leads: 0 },
        { date: "Day 6", day: "Sat", calls: 0, leads: 0 },
        { date: "Day 7", day: "Sun", calls: 0, leads: 0 },
      ];

  const maxDailyValue = Math.max(...dailyData.map((d) => Math.max(d.calls, d.leads, 1)), 5);

  // Funnel calculations
  const totalCalls = stats?.total_calls || 0;
  const totalLeads = stats?.total_leads || 0;
  const qualLeads = stats?.qualified_leads || 0;
  const totalBooked = stats?.total_appointments || 0;

  const funnelSteps = [
    {
      label: "1. Incoming Conversations",
      count: totalCalls,
      pct: 100,
      barColor: "bg-blue-500",
      textColor: "text-blue-400",
      subtext: "Callers connected with Nova AI",
    },
    {
      label: "2. Leads Identified",
      count: totalLeads,
      pct: totalCalls > 0 ? Math.min(100, Math.round((totalLeads / totalCalls) * 100)) : 0,
      barColor: "bg-indigo-500",
      textColor: "text-indigo-400",
      subtext: "Collected caller contact details",
    },
    {
      label: "3. Qualified Leads",
      count: qualLeads,
      pct: totalCalls > 0 ? Math.min(100, Math.round((qualLeads / totalCalls) * 100)) : 0,
      barColor: "bg-emerald-500",
      textColor: "text-emerald-400",
      subtext: "Matches target criteria & budget",
    },
    {
      label: "4. Appointments Booked",
      count: totalBooked,
      pct: totalCalls > 0 ? Math.min(100, Math.round((totalBooked / totalCalls) * 100)) : 0,
      barColor: "bg-purple-500",
      textColor: "text-purple-400",
      subtext: "Confirmed calendar time slots",
    },
  ];

  if (loading) {
    return (
      <div className="flex h-96 items-center justify-center">
        <div className="flex flex-col items-center gap-3">
          <div className="h-10 w-10 animate-spin rounded-full border-2 border-indigo-500 border-t-transparent"></div>
          <p className="text-xs text-zinc-400 font-mono tracking-wider uppercase">Loading Analytics...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-8">
      {/* Top Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-white flex items-center gap-3">
            Overview
            <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-medium bg-indigo-500/10 text-indigo-400 border border-indigo-500/20">
              Live Production
            </span>
          </h1>
          <p className="mt-1.5 text-sm text-zinc-400">
            Real-time analytics for voice conversations, lead qualification, and calendar bookings.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={() => fetchStats(true)}
            disabled={refreshing}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-white/5 hover:bg-white/10 border border-white/10 text-xs font-medium text-zinc-300 transition-all hover:scale-105 active:scale-95 disabled:opacity-50 cursor-pointer"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? "animate-spin text-indigo-400" : ""}`} />
            {refreshing ? "Syncing..." : "Refresh Stats"}
          </button>
        </div>
      </div>

      {/* Quick Action Banner */}
      <div className="relative overflow-hidden rounded-2xl bg-gradient-to-r from-indigo-900/40 via-purple-900/30 to-zinc-900/50 border border-indigo-500/25 p-6 shadow-xl shadow-indigo-950/20">
        <div className="absolute inset-0 bg-[radial-gradient(circle_at_top_right,rgba(99,102,241,0.15),transparent_50%)]" />
        <div className="relative flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="flex items-center gap-4">
            <div className="h-12 w-12 rounded-xl bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center shadow-lg shadow-indigo-500/30 shrink-0">
              <Sparkles className="h-6 w-6 text-white" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-lg font-semibold text-white">Nova AI Agent is Active & Inbound Ready</h2>
                <span className="flex h-2 w-2 relative">
                  <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
                  <span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-500"></span>
                </span>
              </div>
              <p className="text-sm text-zinc-300/80 mt-0.5">
                Connected to Google Calendar and Notification Engine. Ready to book appointments and qualify leads.
              </p>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <div className="px-3.5 py-2 rounded-xl bg-black/40 border border-white/10 flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-indigo-400" />
              <span className="text-xs text-zinc-300 font-mono">Conflict Protection: ON</span>
            </div>
            <div className="px-3.5 py-2 rounded-xl bg-emerald-500/10 border border-emerald-500/20 flex items-center gap-2">
              <Zap className="h-4 w-4 text-emerald-400" />
              <span className="text-xs text-emerald-300 font-medium">Auto-Sync Active</span>
            </div>
          </div>
        </div>
      </div>

      {/* Metrics Grid */}
      <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-4">
        {metrics.map((metric) => (
          <div
            key={metric.name}
            className={`group relative overflow-hidden rounded-2xl bg-[#12141A]/90 border ${metric.border} p-6 transition-all hover:bg-white/[0.07] hover:scale-[1.02] shadow-lg`}
          >
            <div className={`absolute -right-6 -top-6 h-28 w-28 rounded-full ${metric.bg} blur-2xl transition-all group-hover:scale-150`} />
            
            <div className="relative flex items-center justify-between">
              <div>
                <p className="text-xs font-semibold uppercase tracking-wider text-zinc-400">{metric.name}</p>
                <p className="mt-2 text-3xl font-bold tracking-tight text-white font-mono">
                  {metric.value.toLocaleString()}
                </p>
              </div>
              <div className={`rounded-xl ${metric.bg} p-3 border border-white/5`}>
                <metric.icon className={`h-6 w-6 ${metric.color}`} />
              </div>
            </div>
            
            <div className="relative mt-4 flex items-center justify-between text-xs">
              <div className="flex items-center gap-1.5 font-medium">
                <TrendingUp className="h-3.5 w-3.5 text-emerald-400" />
                <span className="text-emerald-400">{metric.trend}</span>
                <span className="text-zinc-500">vs prior period</span>
              </div>
            </div>

            <p className="relative mt-2 text-[11px] text-zinc-500">{metric.description}</p>
          </div>
        ))}
      </div>

      {/* Analytics Charts Grid */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Chart 1: 7-Day Conversation & Lead Volume */}
        <div className="rounded-2xl bg-[#12141A]/90 border border-white/10 p-6 flex flex-col justify-between shadow-xl">
          <div>
            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-base font-semibold text-white flex items-center gap-2">
                  <MessageSquare className="h-4 w-4 text-blue-400" />
                  Conversation & Lead Volume
                </h3>
                <p className="text-xs text-zinc-400 mt-1">7-day breakdown of inbound conversations vs parsed leads</p>
              </div>
              <div className="flex items-center gap-4 text-xs font-medium">
                <div className="flex items-center gap-1.5">
                  <span className="h-2.5 w-2.5 rounded-full bg-blue-500" />
                  <span className="text-zinc-300">Conversations</span>
                </div>
                <div className="flex items-center gap-1.5">
                  <span className="h-2.5 w-2.5 rounded-full bg-indigo-400" />
                  <span className="text-zinc-300">Leads</span>
                </div>
              </div>
            </div>

            {/* Custom SVG / Bar Visualizer */}
            <div className="mt-8 h-56 flex items-end justify-between gap-3 px-2 pt-6 pb-2 border-b border-white/10">
              {dailyData.map((d, idx) => {
                const callsHeight = Math.max(8, Math.round((d.calls / maxDailyValue) * 160));
                const leadsHeight = Math.max(6, Math.round((d.leads / maxDailyValue) * 160));
                const isHovered = activeBarIndex === idx;

                return (
                  <div
                    key={d.date || idx}
                    onMouseEnter={() => setActiveBarIndex(idx)}
                    onMouseLeave={() => setActiveBarIndex(null)}
                    className="flex-1 flex flex-col items-center gap-2 group cursor-pointer relative"
                  >
                    {/* Tooltip on hover */}
                    {isHovered && (
                      <div className="absolute -top-12 z-30 px-2.5 py-1.5 rounded-lg bg-zinc-900 border border-zinc-700 text-[11px] text-white whitespace-nowrap shadow-xl">
                        <span className="font-semibold text-indigo-300">{d.day}:</span> {d.calls} calls, {d.leads} leads
                      </div>
                    )}

                    {/* Bars container */}
                    <div className="w-full flex items-end justify-center gap-1.5 h-44">
                      {/* Calls Bar */}
                      <div
                        style={{ height: `${callsHeight}px` }}
                        className={`w-3 sm:w-4 rounded-t-md transition-all duration-300 ${
                          isHovered ? "bg-blue-400 shadow-lg shadow-blue-500/50" : "bg-blue-500/80 hover:bg-blue-400"
                        }`}
                      />
                      {/* Leads Bar */}
                      <div
                        style={{ height: `${leadsHeight}px` }}
                        className={`w-3 sm:w-4 rounded-t-md transition-all duration-300 ${
                          isHovered ? "bg-indigo-300 shadow-lg shadow-indigo-500/50" : "bg-indigo-500/80 hover:bg-indigo-400"
                        }`}
                      />
                    </div>
                    {/* Day label */}
                    <span className={`text-[11px] font-mono ${isHovered ? "text-indigo-400 font-bold" : "text-zinc-500"}`}>
                      {d.day}
                    </span>
                  </div>
                );
              })}
            </div>
          </div>

          <div className="mt-4 flex items-center justify-between text-xs text-zinc-500">
            <span>Peak Activity: Last 7 Days</span>
            <span className="font-mono text-zinc-400">Total Calls: {totalCalls}</span>
          </div>
        </div>

        {/* Chart 2: Lead Conversion Funnel */}
        <div className="rounded-2xl bg-[#12141A]/90 border border-white/10 p-6 flex flex-col justify-between shadow-xl">
          <div>
            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-base font-semibold text-white flex items-center gap-2">
                  <TrendingUp className="h-4 w-4 text-emerald-400" />
                  Conversion & Booking Funnel
                </h3>
                <p className="text-xs text-zinc-400 mt-1">End-to-end conversion efficiency from incoming call to confirmed booking</p>
              </div>
              <div className="px-2.5 py-1 rounded-lg bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 text-xs font-mono font-medium">
                {stats?.funnel?.booking_conversion_rate ?? 0}% Booked
              </div>
            </div>

            {/* Funnel Progress Bars */}
            <div className="mt-6 space-y-4">
              {funnelSteps.map((step) => (
                <div key={step.label} className="space-y-1.5">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-medium text-zinc-300">{step.label}</span>
                    <div className="flex items-center gap-2">
                      <span className={`font-mono font-semibold ${step.textColor}`}>{step.count}</span>
                      <span className="text-zinc-500 text-[11px]">({step.pct}%)</span>
                    </div>
                  </div>
                  <div className="h-3 w-full rounded-full bg-white/5 overflow-hidden p-0.5 border border-white/5">
                    <div
                      style={{ width: `${Math.max(step.pct, 4)}%` }}
                      className={`h-full rounded-full ${step.barColor} transition-all duration-500`}
                    />
                  </div>
                  <p className="text-[10px] text-zinc-500">{step.subtext}</p>
                </div>
              ))}
            </div>
          </div>

          <div className="mt-6 pt-4 border-t border-white/10 flex items-center justify-between text-xs">
            <span className="text-zinc-400">Qualification Rate:</span>
            <span className="font-mono text-emerald-400 font-semibold">
              {stats?.funnel?.qualification_rate ?? 0}% of leads qualified
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
