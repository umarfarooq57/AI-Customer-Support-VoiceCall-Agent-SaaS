"use client";

import { useEffect, useState } from "react";
import { PhoneIncoming, Search, Filter, ArrowUpRight, Play, Square } from "lucide-react";

interface Call {
  id: string;
  status: string;
  direction: string;
  duration_seconds: number;
  created_at: string;
  summary: string | null;
  recording_url: string | null;
  customer: {
    name: string;
    phone: string;
  } | null;
  has_lead: boolean;
}

export default function CallsPage() {
  const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000/api/v1";
  const [calls, setCalls] = useState<Call[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchCalls = async () => {
      try {
        const res = await fetch(`${API_BASE}/dashboard/calls`);
        const data = await res.json();
        setCalls(data.items || []);
      } catch (error) {
        console.error("Failed to fetch calls", error);
      } finally {
        setLoading(false);
      }
    };

    fetchCalls();
  }, []);

  const formatDuration = (seconds: number) => {
    const m = Math.floor(seconds / 60);
    const s = seconds % 60;
    return `${m}m ${s}s`;
  };

  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-white flex items-center gap-3">
            <PhoneIncoming className="h-8 w-8 text-indigo-500" />
            Call History
          </h1>
          <p className="mt-2 text-sm text-zinc-400">
            View all inbound calls answered by your AI Voice Agent.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <div className="relative">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-zinc-500" />
            <input 
              type="text" 
              placeholder="Search calls..." 
              className="bg-[#161920] border border-white/10 rounded-lg pl-9 pr-4 py-2 text-sm text-white placeholder-zinc-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/50"
            />
          </div>
          <button className="flex items-center gap-2 bg-[#161920] border border-white/10 rounded-lg px-4 py-2 text-sm text-white hover:bg-white/5 transition-colors">
            <Filter className="h-4 w-4" />
            Filters
          </button>
        </div>
      </div>

      {/* Table */}
      <div className="rounded-2xl border border-white/10 bg-[#161920]/50 overflow-hidden backdrop-blur-sm">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm text-zinc-400">
            <thead className="bg-white/5 text-zinc-300 font-medium">
              <tr>
                <th className="px-6 py-4">Customer</th>
                <th className="px-6 py-4">Date & Time</th>
                <th className="px-6 py-4">Duration</th>
                <th className="px-6 py-4">Status</th>
                <th className="px-6 py-4">Summary</th>
                <th className="px-6 py-4 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/5">
              {loading ? (
                <tr>
                  <td colSpan={6} className="px-6 py-12 text-center text-zinc-500">
                    Loading call records...
                  </td>
                </tr>
              ) : calls.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-6 py-12 text-center text-zinc-500">
                    No calls found yet.
                  </td>
                </tr>
              ) : (
                calls.map((call) => (
                  <tr key={call.id} className="hover:bg-white/[0.02] transition-colors">
                    <td className="px-6 py-4">
                      <div className="flex flex-col">
                        <span className="font-medium text-white">
                          {call.customer?.name || "Unknown Caller"}
                        </span>
                        <span className="text-xs text-zinc-500">
                          {call.customer?.phone || "No phone"}
                        </span>
                      </div>
                    </td>
                    <td className="px-6 py-4">
                      <div className="flex flex-col">
                        <span className="text-zinc-300">
                          {new Date(call.created_at).toLocaleDateString()}
                        </span>
                        <span className="text-xs text-zinc-500">
                          {new Date(call.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                        </span>
                      </div>
                    </td>
                    <td className="px-6 py-4 text-zinc-300">
                      {formatDuration(call.duration_seconds)}
                    </td>
                    <td className="px-6 py-4">
                      <span className={`inline-flex items-center rounded-full px-2 py-1 text-xs font-medium ring-1 ring-inset ${
                        call.status === "completed" 
                          ? "bg-emerald-400/10 text-emerald-400 ring-emerald-400/20"
                          : "bg-amber-400/10 text-amber-400 ring-amber-400/20"
                      }`}>
                        {call.status}
                      </span>
                    </td>
                    <td className="px-6 py-4 max-w-xs">
                      <p className="truncate text-zinc-400">
                        {call.summary || "No summary available"}
                      </p>
                    </td>
                    <td className="px-6 py-4 text-right">
                      <div className="flex items-center justify-end gap-2">
                        {call.recording_url && (
                          <button className="p-2 text-zinc-400 hover:text-indigo-400 hover:bg-indigo-400/10 rounded-lg transition-colors" title="Play Recording">
                            <Play className="h-4 w-4" />
                          </button>
                        )}
                        <button className="p-2 text-zinc-400 hover:text-white hover:bg-white/5 rounded-lg transition-colors" title="View Details">
                          <ArrowUpRight className="h-4 w-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
        
        {/* Pagination placeholder */}
        <div className="flex items-center justify-between border-t border-white/5 px-6 py-4 bg-white/[0.01]">
          <span className="text-sm text-zinc-500">
            Showing <span className="font-medium text-white">{calls.length}</span> results
          </span>
          <div className="flex gap-2">
            <button className="rounded-lg border border-white/10 px-3 py-1 text-sm text-zinc-400 hover:bg-white/5 disabled:opacity-50">Previous</button>
            <button className="rounded-lg border border-white/10 px-3 py-1 text-sm text-zinc-400 hover:bg-white/5 disabled:opacity-50">Next</button>
          </div>
        </div>
      </div>
    </div>
  );
}
