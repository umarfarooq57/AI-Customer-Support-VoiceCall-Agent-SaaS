"use client";

import { useEffect, useState } from "react";
import { Users, Mail, Phone, Calendar, ArrowUpRight, Star } from "lucide-react";

interface Lead {
  id: string;
  call_id: string | null;
  status: string;
  qualification_score: number;
  is_qualified: boolean;
  full_name: string;
  phone: string;
  email: string;
  service_needed: string;
  preferred_date: string;
  preferred_time: string;
  created_at: string;
}

export default function LeadsPage() {
  const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000/api/v1";
  const [leads, setLeads] = useState<Lead[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchLeads = async () => {
      try {
        const res = await fetch(`${API_BASE}/dashboard/leads`);
        const data = await res.json();
        setLeads(data.items || []);
      } catch (error) {
        console.error("Failed to fetch leads", error);
      } finally {
        setLoading(false);
      }
    };

    fetchLeads();
  }, []);

  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-white flex items-center gap-3">
            <Users className="h-8 w-8 text-emerald-500" />
            Qualified Leads
          </h1>
          <p className="mt-2 text-sm text-zinc-400">
            Leads automatically qualified and scored by your AI Agent.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <button className="flex items-center gap-2 bg-emerald-500 hover:bg-emerald-600 text-white rounded-lg px-4 py-2 text-sm font-medium transition-colors shadow-lg shadow-emerald-500/20">
            Export Leads
          </button>
        </div>
      </div>

      {/* Grid of Leads */}
      {loading ? (
        <div className="flex h-64 items-center justify-center">
          <div className="h-8 w-8 animate-spin rounded-full border-2 border-emerald-500 border-t-transparent"></div>
        </div>
      ) : leads.length === 0 ? (
        <div className="rounded-2xl border border-white/10 bg-white/5 p-12 text-center">
          <Star className="mx-auto h-12 w-12 text-zinc-500 mb-4 opacity-50" />
          <h3 className="text-lg font-medium text-white">No leads yet</h3>
          <p className="mt-2 text-zinc-400">When your AI agent qualifies a caller, they will appear here.</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-6 md:grid-cols-2 xl:grid-cols-3">
          {leads.map((lead) => (
            <div 
              key={lead.id} 
              className="group relative flex flex-col justify-between rounded-2xl border border-white/10 bg-[#161920]/80 p-6 hover:bg-white/5 transition-all"
            >
              <div>
                <div className="flex items-start justify-between">
                  <div className="flex items-center gap-3">
                    <div className="h-10 w-10 rounded-full bg-gradient-to-br from-emerald-400 to-teal-500 flex items-center justify-center text-white font-bold text-lg shadow-lg shadow-emerald-500/20">
                      {lead.full_name ? lead.full_name.charAt(0).toUpperCase() : "?"}
                    </div>
                    <div>
                      <h3 className="font-semibold text-white">{lead.full_name || "Unknown"}</h3>
                      <span className={`inline-flex items-center rounded-full px-2 py-0.5 text-[10px] font-medium uppercase tracking-wider ${
                        lead.is_qualified 
                          ? "bg-emerald-400/10 text-emerald-400 border border-emerald-400/20"
                          : "bg-zinc-500/10 text-zinc-400 border border-zinc-500/20"
                      }`}>
                        {lead.status}
                      </span>
                    </div>
                  </div>
                  <div className="flex items-center gap-1 bg-white/5 rounded-lg px-2 py-1">
                    <Star className="h-3 w-3 text-amber-400 fill-amber-400" />
                    <span className="text-sm font-bold text-white">{lead.qualification_score}</span>
                  </div>
                </div>

                <div className="mt-6 space-y-3">
                  {lead.phone && (
                    <div className="flex items-center gap-3 text-sm text-zinc-300">
                      <Phone className="h-4 w-4 text-zinc-500" />
                      {lead.phone}
                    </div>
                  )}
                  {lead.email && (
                    <div className="flex items-center gap-3 text-sm text-zinc-300">
                      <Mail className="h-4 w-4 text-zinc-500" />
                      {lead.email}
                    </div>
                  )}
                  {lead.service_needed && (
                    <div className="flex items-start gap-3 text-sm text-zinc-300 mt-4 pt-4 border-t border-white/5">
                      <span className="font-medium text-white shrink-0">Service:</span>
                      <span className="text-zinc-400">{lead.service_needed}</span>
                    </div>
                  )}
                  {(lead.preferred_date || lead.preferred_time) && (
                    <div className="flex items-start gap-3 text-sm text-zinc-300">
                      <Calendar className="h-4 w-4 text-zinc-500 shrink-0 mt-0.5" />
                      <span className="text-zinc-400">
                        Prefers: {lead.preferred_date} {lead.preferred_time}
                      </span>
                    </div>
                  )}
                </div>
              </div>

              <div className="mt-6 pt-4 border-t border-white/5 flex items-center justify-between">
                <span className="text-xs text-zinc-500">
                  {new Date(lead.created_at).toLocaleDateString()}
                </span>
                <button className="text-sm font-medium text-emerald-400 hover:text-emerald-300 flex items-center gap-1 transition-colors">
                  View Details <ArrowUpRight className="h-4 w-4" />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
