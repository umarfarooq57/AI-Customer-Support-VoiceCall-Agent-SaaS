"use client";

import { useEffect, useState } from "react";
import { Calendar, Video, Clock, CheckCircle, ExternalLink, User, Phone, Mail, Sparkles, RefreshCw } from "lucide-react";

interface Customer {
  id: string;
  name: string;
  phone: string | null;
  email: string | null;
}

interface Appointment {
  id: string;
  title: string;
  service_type: string | null;
  status: string;
  start_time: string | null;
  end_time: string | null;
  google_meet_url: string | null;
  google_event_id: string | null;
  notes: string | null;
  customer: Customer | null;
  created_at: string | null;
}

export default function AppointmentsPage() {
  const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000/api/v1";
  const [appointments, setAppointments] = useState<Appointment[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  const fetchAppointments = async () => {
    try {
      const res = await fetch(`${API_BASE}/dashboard/appointments`);
      if (res.ok) {
        const data = await res.json();
        setAppointments(data.items || []);
      }
    } catch (error) {
      console.error("Failed to fetch appointments", error);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  useEffect(() => {
    fetchAppointments();
  }, []);

  const handleRefresh = () => {
    setRefreshing(true);
    fetchAppointments();
  };

  const formatDateTime = (isoString: string | null) => {
    if (!isoString) return { date: "TBD", time: "" };
    const dateObj = new Date(isoString);
    const date = dateObj.toLocaleDateString(undefined, {
      weekday: "short",
      month: "short",
      day: "numeric",
      year: "numeric",
    });
    const time = dateObj.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    return { date, time };
  };

  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-white flex items-center gap-3">
            <Calendar className="h-8 w-8 text-purple-400" />
            Appointments
          </h1>
          <p className="mt-2 text-sm text-zinc-400">
            Bookings scheduled automatically by Nova AI Voice Receptionist & synced with Google Calendar.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={handleRefresh}
            disabled={refreshing}
            className="flex items-center gap-2 rounded-lg border border-white/10 bg-[#161920] px-4 py-2 text-sm text-zinc-300 hover:bg-white/5 transition-colors disabled:opacity-50"
          >
            <RefreshCw className={`h-4 w-4 ${refreshing ? "animate-spin text-purple-400" : ""}`} />
            Refresh
          </button>
        </div>
      </div>

      {loading ? (
        <div className="flex h-64 items-center justify-center">
          <div className="h-8 w-8 animate-spin rounded-full border-2 border-purple-500 border-t-transparent"></div>
        </div>
      ) : appointments.length === 0 ? (
        <div className="rounded-2xl border border-white/10 bg-[#161920]/60 p-12 text-center backdrop-blur-sm">
          <Calendar className="mx-auto h-12 w-12 text-zinc-600 mb-4 opacity-50" />
          <h3 className="text-lg font-medium text-white">No upcoming appointments yet</h3>
          <p className="mt-2 text-zinc-400 max-w-md mx-auto text-sm">
            When you or a customer speaks to Nova to schedule a consultation, it will automatically show up here with a Google Meet link.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-6 md:grid-cols-2 lg:grid-cols-3">
          {appointments.map((appt) => {
            const { date, time } = formatDateTime(appt.start_time);
            return (
              <div
                key={appt.id}
                className="group relative flex flex-col justify-between rounded-2xl border border-white/10 bg-[#161920]/80 p-6 backdrop-blur-sm hover:border-purple-500/30 hover:bg-white/[0.03] transition-all shadow-lg"
              >
                <div>
                  {/* Top Bar: Service tag & Status */}
                  <div className="flex items-center justify-between gap-2 mb-4">
                    <span className="inline-flex items-center gap-1 text-[11px] font-semibold uppercase tracking-wider text-purple-400 bg-purple-500/10 border border-purple-500/20 px-2.5 py-1 rounded-full">
                      <Sparkles className="h-3 w-3" />
                      {appt.service_type || "Consultation"}
                    </span>
                    <span className="inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium bg-emerald-400/10 text-emerald-400 border border-emerald-400/20">
                      {appt.status}
                    </span>
                  </div>

                  {/* Title */}
                  <h3 className="text-lg font-semibold text-white group-hover:text-purple-300 transition-colors line-clamp-1">
                    {appt.title}
                  </h3>

                  {/* Date & Time Highlight */}
                  <div className="mt-4 flex items-center gap-3 rounded-xl bg-white/5 p-3 text-zinc-300 border border-white/5">
                    <Clock className="h-5 w-5 text-purple-400 shrink-0" />
                    <div className="flex flex-col text-sm">
                      <span className="font-semibold text-white">{date}</span>
                      <span className="text-xs text-zinc-400">{time} (30 mins)</span>
                    </div>
                  </div>

                  {/* Customer Info */}
                  <div className="mt-4 space-y-2 text-sm text-zinc-400 border-t border-white/5 pt-4">
                    <div className="flex items-center gap-2">
                      <User className="h-4 w-4 text-zinc-500 shrink-0" />
                      <span className="text-zinc-200 font-medium">
                        {appt.customer?.name || "Client"}
                      </span>
                    </div>
                    {appt.customer?.phone && (
                      <div className="flex items-center gap-2">
                        <Phone className="h-4 w-4 text-zinc-500 shrink-0" />
                        <span>{appt.customer.phone}</span>
                      </div>
                    )}
                    {appt.customer?.email && (
                      <div className="flex items-center gap-2 truncate">
                        <Mail className="h-4 w-4 text-zinc-500 shrink-0" />
                        <span className="truncate">{appt.customer.email}</span>
                      </div>
                    )}
                  </div>
                </div>

                {/* Footer action: Google Meet button */}
                <div className="mt-6 pt-4 border-t border-white/5 flex items-center justify-between">
                  {appt.google_meet_url ? (
                    <a
                      href={appt.google_meet_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-2 text-sm font-semibold text-purple-400 hover:text-purple-300 transition-colors group-hover:underline"
                    >
                      <Video className="h-4 w-4" />
                      Join Google Meet
                      <ExternalLink className="h-3 w-3" />
                    </a>
                  ) : (
                    <span className="text-xs text-zinc-500 flex items-center gap-1">
                      <CheckCircle className="h-3 w-3 text-emerald-400" /> Confirmed
                    </span>
                  )}

                  <span className="text-[11px] text-zinc-500">
                    {appt.created_at ? new Date(appt.created_at).toLocaleDateString() : ""}
                  </span>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
