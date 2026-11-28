"use client";

import { useState, useEffect } from "react";
import { 
  Settings, 
  Save, 
  Key, 
  Bell, 
  User, 
  Bot, 
  Sparkles, 
  CheckCircle, 
  Phone, 
  Copy, 
  Check, 
  AlertCircle,
  HelpCircle
} from "lucide-react";

interface SettingsState {
  company_name: string;
  business_type: string;
  support_phone: string;
  timezone: string;
  agent_name: string;
  welcome_greeting: string;
  custom_instructions: string;
  language: string;
  elevenlabs_voice_id: string;
  twilio_phone_number: string;
  twilio_account_sid: string;
  twilio_auth_token: string;
  twilio_webhook_url: string;
  gemini_api_key: string;
  elevenlabs_api_key: string;
  google_client_id: string;
  resend_api_key: string;
  airtable_api_key: string;
  airtable_base_id: string;
  notify_email: string;
  notify_on_call_summary: boolean;
  notify_on_lead_qualified: boolean;
  notify_on_appointment_booked: boolean;
  notify_sms_high_priority: boolean;
}

const defaultSettings: SettingsState = {
  company_name: "Acme Corp",
  business_type: "general",
  support_phone: "+1 (555) 123-4567",
  timezone: "UTC",
  agent_name: "Nova",
  welcome_greeting: "Hi there! Welcome to Acme Corp. I'm Nova, your virtual assistant. How can I help you today?",
  custom_instructions: "",
  language: "en",
  elevenlabs_voice_id: "21m00Tcm4TlvDq8ikWAM",
  twilio_phone_number: "",
  twilio_account_sid: "",
  twilio_auth_token: "",
  twilio_webhook_url: "http://127.0.0.1:8000/api/v1/webhooks/twilio/inbound",
  gemini_api_key: "",
  elevenlabs_api_key: "",
  google_client_id: "",
  resend_api_key: "",
  airtable_api_key: "",
  airtable_base_id: "",
  notify_email: "admin@acmecorp.com",
  notify_on_call_summary: true,
  notify_on_lead_qualified: true,
  notify_on_appointment_booked: true,
  notify_sms_high_priority: false,
};

export default function SettingsPage() {
  const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000/api/v1";
  const [formData, setFormData] = useState<SettingsState>(defaultSettings);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [success, setSuccess] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState("telephony");
  const [copiedWebhook, setCopiedWebhook] = useState(false);

  // Load real settings from backend on mount
  useEffect(() => {
    const fetchSettings = async () => {
      try {
        const res = await fetch(`${API_BASE}/settings`);
        if (res.ok) {
          const data = await res.json();
          setFormData((prev) => ({ ...prev, ...data }));
        }
      } catch (err) {
        console.error("Failed to load settings from backend:", err);
      } finally {
        setLoading(false);
      }
    };

    fetchSettings();
  }, []);

  const handleChange = (field: keyof SettingsState, value: any) => {
    setFormData((prev) => ({ ...prev, [field]: value }));
  };

  const handleCopyWebhook = () => {
    navigator.clipboard.writeText(formData.twilio_webhook_url);
    setCopiedWebhook(true);
    setTimeout(() => setCopiedWebhook(false), 2000);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setSuccess(false);
    setErrorMessage(null);

    try {
      const res = await fetch(`${API_BASE}/settings`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(formData),
      });

      if (!res.ok) {
        throw new Error(`Failed to save settings: ${res.statusText}`);
      }

      setSuccess(true);
      setTimeout(() => setSuccess(false), 4000);
    } catch (err: any) {
      console.error("Error saving settings:", err);
      setErrorMessage(err.message || "Failed to save settings");
    } finally {
      setSaving(false);
    }
  };

  const tabs = [
    { id: "telephony", label: "Phone & Twilio", icon: Phone },
    { id: "ai-agent", label: "AI Voice Agent", icon: Bot },
    { id: "profile", label: "Profile", icon: User },
    { id: "integrations", label: "Integrations & Keys", icon: Key },
    { id: "notifications", label: "Notifications", icon: Bell },
  ];

  if (loading) {
    return (
      <div className="flex h-64 items-center justify-center">
        <div className="h-8 w-8 animate-spin rounded-full border-2 border-indigo-500 border-t-transparent" />
      </div>
    );
  }

  return (
    <div className="space-y-8 max-w-5xl">
      {/* Header */}
      <div>
        <h1 className="text-3xl font-bold tracking-tight text-white flex items-center gap-3">
          <Settings className="h-8 w-8 text-indigo-400" />
          Settings & Configuration
        </h1>
        <p className="mt-2 text-sm text-zinc-400">
          Configure your incoming phone telephony, AI receptionist persona, calendar, and API integrations.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-4 gap-8">
        {/* Settings Navigation Sidebar */}
        <div className="md:col-span-1 space-y-1">
          {tabs.map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`w-full flex items-center gap-3 rounded-xl px-4 py-3 text-sm font-medium transition-all ${
                activeTab === tab.id
                  ? "bg-indigo-500/10 text-indigo-400 border border-indigo-500/20 shadow-sm"
                  : "text-zinc-400 hover:bg-white/5 hover:text-white"
              }`}
            >
              <tab.icon className="h-4 w-4 shrink-0" />
              <span>{tab.label}</span>
            </button>
          ))}
        </div>

        {/* Settings Form Content */}
        <div className="md:col-span-3">
          <form onSubmit={handleSave} className="space-y-8 rounded-2xl border border-white/10 bg-[#161920]/80 p-8 backdrop-blur-sm shadow-xl">
            
            {/* ── Twilio Telephony Tab ── */}
            {activeTab === "telephony" && (
              <div className="space-y-6">
                <div className="flex items-center gap-3">
                  <div className="h-10 w-10 rounded-xl bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center shadow-lg shadow-indigo-500/20">
                    <Phone className="h-5 w-5 text-white" />
                  </div>
                  <div>
                    <h3 className="text-lg font-medium text-white">Twilio Telephony (Live Phone Calling)</h3>
                    <p className="text-xs text-zinc-400">Connect a real phone number so callers can speak directly with Nova.</p>
                  </div>
                </div>

                {/* Important Telephony Instructions Box */}
                <div className="rounded-xl bg-gradient-to-r from-indigo-500/10 via-purple-500/10 to-indigo-500/10 border border-indigo-500/20 p-4 space-y-2">
                  <div className="flex items-center gap-2 text-indigo-300 font-semibold text-sm">
                    <Sparkles className="h-4 w-4 text-indigo-400" />
                    How to Connect Your Twilio Phone Number Tomorrow
                  </div>
                  <p className="text-xs text-zinc-300 leading-relaxed">
                    1. Jab aap Twilio se phone number purchase karein, us number ko neeche <strong>Twilio Phone Number</strong> field mein enter karein.
                    <br />
                    2. Twilio Console mein apne number ki settings kholen, aur <strong>&quot;A Call Comes In&quot; (Voice Webhook)</strong> mein neeche diya gaya Webhook URL paste kar dein:
                  </p>
                  
                  {/* Copyable Webhook URL */}
                  <div className="flex items-center gap-2 mt-2">
                    <input
                      type="text"
                      readOnly
                      value={formData.twilio_webhook_url}
                      className="flex-1 rounded-lg border border-indigo-500/30 bg-[#0F1115] px-3 py-2 text-xs font-mono text-indigo-300 select-all outline-none"
                    />
                    <button
                      type="button"
                      onClick={handleCopyWebhook}
                      className="flex items-center gap-1.5 px-3 py-2 rounded-lg bg-indigo-500/20 hover:bg-indigo-500/30 text-indigo-300 border border-indigo-500/30 text-xs font-medium transition-colors"
                    >
                      {copiedWebhook ? <Check className="h-3.5 w-3.5 text-emerald-400" /> : <Copy className="h-3.5 w-3.5" />}
                      {copiedWebhook ? "Copied!" : "Copy"}
                    </button>
                  </div>
                </div>

                <div className="space-y-4">
                  <div>
                    <label className="block text-sm font-medium text-zinc-300">
                      Twilio Phone Number
                      <span className="text-xs text-zinc-500 ml-2">(e.g. +1234567890)</span>
                    </label>
                    <input
                      type="text"
                      value={formData.twilio_phone_number}
                      onChange={(e) => handleChange("twilio_phone_number", e.target.value)}
                      placeholder="+1 (202) 555-0199 (Abhi khali chorr sakte hain agar number nahi hai)"
                      className="mt-1 block w-full rounded-lg border border-white/10 bg-white/5 px-4 py-2 text-white placeholder-zinc-500 focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500 outline-none transition-all text-sm"
                    />
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div>
                      <label className="block text-sm font-medium text-zinc-300">Twilio Account SID</label>
                      <input
                        type="text"
                        value={formData.twilio_account_sid}
                        onChange={(e) => handleChange("twilio_account_sid", e.target.value)}
                        placeholder="ACxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
                        className="mt-1 block w-full rounded-lg border border-white/10 bg-white/5 px-4 py-2 text-white font-mono text-xs placeholder-zinc-500 focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500 outline-none transition-all"
                      />
                    </div>
                    <div>
                      <label className="block text-sm font-medium text-zinc-300">Twilio Auth Token</label>
                      <input
                        type="password"
                        value={formData.twilio_auth_token}
                        onChange={(e) => handleChange("twilio_auth_token", e.target.value)}
                        placeholder="Enter Twilio Auth Token"
                        className="mt-1 block w-full rounded-lg border border-white/10 bg-white/5 px-4 py-2 text-white font-mono text-xs placeholder-zinc-500 focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500 outline-none transition-all"
                      />
                    </div>
                  </div>

                  <div>
                    <label className="block text-sm font-medium text-zinc-300">
                      Human Transfer Phone Number
                      <span className="text-xs text-zinc-500 ml-2">(When caller requests a human)</span>
                    </label>
                    <input
                      type="text"
                      value={formData.support_phone}
                      onChange={(e) => handleChange("support_phone", e.target.value)}
                      placeholder="+1 (555) 123-4567"
                      className="mt-1 block w-full rounded-lg border border-white/10 bg-white/5 px-4 py-2 text-white placeholder-zinc-500 focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500 outline-none transition-all text-sm"
                    />
                  </div>
                </div>
              </div>
            )}

            {/* ── AI Agent Tab ── */}
            {activeTab === "ai-agent" && (
              <div className="space-y-6">
                <div className="flex items-center gap-3">
                  <div className="h-10 w-10 rounded-xl bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center shadow-lg shadow-indigo-500/20">
                    <Sparkles className="h-5 w-5 text-white" />
                  </div>
                  <div>
                    <h3 className="text-lg font-medium text-white">AI Agent Configuration</h3>
                    <p className="text-sm text-zinc-400">Customize Nova&apos;s receptionist persona and prompt directives.</p>
                  </div>
                </div>

                <div className="space-y-4">
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div>
                      <label className="block text-sm font-medium text-zinc-300">Agent Name</label>
                      <input
                        type="text"
                        value={formData.agent_name}
                        onChange={(e) => handleChange("agent_name", e.target.value)}
                        className="mt-1 block w-full rounded-lg border border-white/10 bg-white/5 px-4 py-2 text-white placeholder-zinc-500 focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500 outline-none transition-all text-sm"
                      />
                    </div>
                    <div>
                      <label className="block text-sm font-medium text-zinc-300">Primary Language</label>
                      <select 
                        value={formData.language}
                        onChange={(e) => handleChange("language", e.target.value)}
                        className="mt-1 block w-full rounded-lg border border-white/10 bg-white/5 px-4 py-2 text-white focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500 outline-none transition-all text-sm"
                      >
                        <option value="en">English (US/UK)</option>
                        <option value="ur">Urdu / Hinglish (Adaptive)</option>
                        <option value="es">Spanish</option>
                        <option value="ar">Arabic</option>
                      </select>
                    </div>
                  </div>

                  <div>
                    <label className="block text-sm font-medium text-zinc-300">Welcome Greeting</label>
                    <textarea
                      rows={2}
                      value={formData.welcome_greeting}
                      onChange={(e) => handleChange("welcome_greeting", e.target.value)}
                      className="mt-1 block w-full rounded-lg border border-white/10 bg-white/5 px-4 py-2 text-white placeholder-zinc-500 focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500 outline-none transition-all text-sm"
                    />
                  </div>

                  <div>
                    <label className="block text-sm font-medium text-zinc-300">Custom Business Instructions / Knowledge</label>
                    <textarea
                      rows={4}
                      value={formData.custom_instructions}
                      onChange={(e) => handleChange("custom_instructions", e.target.value)}
                      placeholder="Add specific instructions for Nova (e.g., standard pricing, discounts, address, specific doctors/staff names, etc.)"
                      className="mt-1 block w-full rounded-lg border border-white/10 bg-white/5 px-4 py-2 text-white placeholder-zinc-500 focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500 outline-none transition-all text-sm"
                    />
                  </div>

                  <div>
                    <label className="block text-sm font-medium text-zinc-300">ElevenLabs Voice ID</label>
                    <input
                      type="text"
                      value={formData.elevenlabs_voice_id}
                      onChange={(e) => handleChange("elevenlabs_voice_id", e.target.value)}
                      placeholder="21m00Tcm4TlvDq8ikWAM (Rachel)"
                      className="mt-1 block w-full rounded-lg border border-white/10 bg-white/5 px-4 py-2 text-white font-mono text-xs placeholder-zinc-500 focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500 outline-none transition-all"
                    />
                  </div>
                </div>

                {/* Capabilities checklist */}
                <div className="rounded-xl bg-white/[0.03] border border-white/[0.06] p-4">
                  <h4 className="text-sm font-medium text-zinc-300 mb-3">Live Capabilities Enabled</h4>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs text-zinc-300">
                    {[
                      "Customer lookup by phone number",
                      "5-field Lead information collection",
                      "Automated lead qualification & scoring",
                      "Google Calendar free/busy availability check",
                      "Instant Google Meet appointment booking",
                      "Emergency transfer to human staff",
                    ].map((cap) => (
                      <div key={cap} className="flex items-center gap-2">
                        <CheckCircle className="h-3.5 w-3.5 text-emerald-400 shrink-0" />
                        <span>{cap}</span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            )}

            {/* ── Profile Tab ── */}
            {activeTab === "profile" && (
              <div className="space-y-4">
                <h3 className="text-lg font-medium text-white">Business Profile</h3>
                <p className="text-sm text-zinc-400">Update your company details used by Nova during customer calls.</p>
                
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                  <div>
                    <label className="block text-sm font-medium text-zinc-300">Company Name</label>
                    <input
                      type="text"
                      value={formData.company_name}
                      onChange={(e) => handleChange("company_name", e.target.value)}
                      className="mt-1 block w-full rounded-lg border border-white/10 bg-white/5 px-4 py-2 text-white placeholder-zinc-500 focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500 outline-none transition-all text-sm"
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-zinc-300">Industry / Business Type</label>
                    <select 
                      value={formData.business_type}
                      onChange={(e) => handleChange("business_type", e.target.value)}
                      className="mt-1 block w-full rounded-lg border border-white/10 bg-white/5 px-4 py-2 text-white focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500 outline-none transition-all text-sm"
                    >
                      <option value="general">General Support</option>
                      <option value="real_estate">Real Estate & Property</option>
                      <option value="healthcare">Healthcare & Doctors</option>
                      <option value="home_services">Home Services (Plumbing, HVAC)</option>
                      <option value="medspa">Medspa & Aesthetics Clinic</option>
                      <option value="agency">Digital / Marketing Agency</option>
                    </select>
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-zinc-300">Timezone</label>
                    <select 
                      value={formData.timezone}
                      onChange={(e) => handleChange("timezone", e.target.value)}
                      className="mt-1 block w-full rounded-lg border border-white/10 bg-white/5 px-4 py-2 text-white focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500 outline-none transition-all text-sm"
                    >
                      <option value="UTC">UTC</option>
                      <option value="America/New_York">Eastern Time (ET)</option>
                      <option value="America/Chicago">Central Time (CT)</option>
                      <option value="America/Denver">Mountain Time (MT)</option>
                      <option value="America/Los_Angeles">Pacific Time (PT)</option>
                      <option value="Asia/Karachi">Pakistan Standard Time (PKT)</option>
                    </select>
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-zinc-300">Notification Email</label>
                    <input
                      type="email"
                      value={formData.notify_email}
                      onChange={(e) => handleChange("notify_email", e.target.value)}
                      className="mt-1 block w-full rounded-lg border border-white/10 bg-white/5 px-4 py-2 text-white placeholder-zinc-500 focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500 outline-none transition-all text-sm"
                    />
                  </div>
                </div>
              </div>
            )}

            {/* ── Integrations Tab ── */}
            {activeTab === "integrations" && (
              <div className="space-y-4">
                <h3 className="text-lg font-medium text-white">API Keys & Integrations</h3>
                <p className="text-sm text-zinc-400">Configure connections to external AI, Calendar, and CRM tools.</p>
                
                <div className="space-y-4">
                  <div className="rounded-xl bg-gradient-to-r from-indigo-500/5 to-purple-500/5 border border-indigo-500/20 p-4">
                    <div className="flex items-center gap-2 mb-2">
                      <Sparkles className="h-4 w-4 text-indigo-400" />
                      <label className="text-sm font-medium text-indigo-300">Google Gemini API Key</label>
                      <span className="text-[10px] bg-indigo-500/20 text-indigo-400 px-2 py-0.5 rounded-full font-medium">CORE ENGINE</span>
                    </div>
                    <input
                      type="password"
                      value={formData.gemini_api_key}
                      onChange={(e) => handleChange("gemini_api_key", e.target.value)}
                      placeholder="Enter Google Gemini API key"
                      className="block w-full rounded-lg border border-indigo-500/20 bg-white/5 px-4 py-2 text-white font-mono text-xs placeholder-zinc-500 focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500 outline-none transition-all"
                    />
                    <p className="mt-1.5 text-xs text-zinc-500">Powering conversational logic and function calls.</p>
                  </div>

                  <div>
                    <label className="block text-sm font-medium text-zinc-300">ElevenLabs API Key</label>
                    <input
                      type="password"
                      value={formData.elevenlabs_api_key}
                      onChange={(e) => handleChange("elevenlabs_api_key", e.target.value)}
                      placeholder="Enter ElevenLabs API key (for realistic voice generation)"
                      className="mt-1 block w-full rounded-lg border border-white/10 bg-white/5 px-4 py-2 text-white font-mono text-xs placeholder-zinc-500 focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500 outline-none transition-all"
                    />
                  </div>

                  <div>
                    <label className="block text-sm font-medium text-zinc-300">Google Calendar Client ID</label>
                    <input
                      type="password"
                      value={formData.google_client_id}
                      onChange={(e) => handleChange("google_client_id", e.target.value)}
                      placeholder="Google OAuth Client ID for Calendar Sync"
                      className="mt-1 block w-full rounded-lg border border-white/10 bg-white/5 px-4 py-2 text-white font-mono text-xs placeholder-zinc-500 focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500 outline-none transition-all"
                    />
                  </div>

                  <div>
                    <label className="block text-sm font-medium text-zinc-300">Resend API Key (Email Confirmations)</label>
                    <input
                      type="password"
                      value={formData.resend_api_key}
                      onChange={(e) => handleChange("resend_api_key", e.target.value)}
                      placeholder="re_xxxxxxxxxxxxxxxxxxxx"
                      className="mt-1 block w-full rounded-lg border border-white/10 bg-white/5 px-4 py-2 text-white font-mono text-xs placeholder-zinc-500 focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500 outline-none transition-all"
                    />
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div>
                      <label className="block text-sm font-medium text-zinc-300">Airtable API Key (CRM)</label>
                      <input
                        type="password"
                        value={formData.airtable_api_key}
                        onChange={(e) => handleChange("airtable_api_key", e.target.value)}
                        placeholder="patxxxxxxxxxxxxxxxxxxxx"
                        className="mt-1 block w-full rounded-lg border border-white/10 bg-white/5 px-4 py-2 text-white font-mono text-xs placeholder-zinc-500 focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500 outline-none transition-all"
                      />
                    </div>
                    <div>
                      <label className="block text-sm font-medium text-zinc-300">Airtable Base ID</label>
                      <input
                        type="text"
                        value={formData.airtable_base_id}
                        onChange={(e) => handleChange("airtable_base_id", e.target.value)}
                        placeholder="appxxxxxxxxxxxxxx"
                        className="mt-1 block w-full rounded-lg border border-white/10 bg-white/5 px-4 py-2 text-white font-mono text-xs placeholder-zinc-500 focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500 outline-none transition-all"
                      />
                    </div>
                  </div>
                </div>
              </div>
            )}

            {/* ── Notifications Tab ── */}
            {activeTab === "notifications" && (
              <div className="space-y-4">
                <h3 className="text-lg font-medium text-white">Notification Preferences</h3>
                <p className="text-sm text-zinc-400">Choose automated email and SMS follow-ups triggered after calls.</p>

                <div className="space-y-3">
                  {[
                    { key: "notify_on_call_summary" as const, label: "Email summary after each conversation" },
                    { key: "notify_on_lead_qualified" as const, label: "Email notification when a new lead is qualified" },
                    { key: "notify_on_appointment_booked" as const, label: "Email confirmation with Google Meet link when appointment is booked" },
                    { key: "notify_sms_high_priority" as const, label: "SMS alerts for high-priority emergency leads" },
                  ].map((item) => (
                    <label key={item.key} className="flex items-center gap-3 rounded-xl p-3 hover:bg-white/5 transition-colors cursor-pointer border border-white/5">
                      <input
                        type="checkbox"
                        checked={formData[item.key]}
                        onChange={(e) => handleChange(item.key, e.target.checked)}
                        className="h-4 w-4 rounded border-white/20 bg-white/5 text-indigo-500 focus:ring-indigo-500 focus:ring-offset-0"
                      />
                      <span className="text-sm text-zinc-300">{item.label}</span>
                    </label>
                  ))}
                </div>
              </div>
            )}

            {/* Error banner */}
            {errorMessage && (
              <div className="flex items-center gap-2 rounded-xl bg-red-500/10 border border-red-500/20 p-4 text-sm text-red-400">
                <AlertCircle className="h-5 w-5 shrink-0" />
                <span>{errorMessage}</span>
              </div>
            )}

            {/* Bottom Actions */}
            <div className="flex items-center justify-between border-t border-white/5 pt-6">
              {success ? (
                <span className="flex items-center gap-2 text-sm font-medium text-emerald-400 animate-in fade-in duration-300">
                  <CheckCircle className="h-4 w-4" />
                  Settings saved to database successfully!
                </span>
              ) : (
                <div />
              )}

              <button
                type="submit"
                disabled={saving}
                className="flex items-center gap-2 rounded-xl bg-indigo-500 px-6 py-2.5 text-sm font-semibold text-white shadow-lg shadow-indigo-500/30 hover:bg-indigo-600 focus:outline-none focus:ring-2 focus:ring-indigo-500 disabled:opacity-50 transition-all cursor-pointer"
              >
                {saving ? (
                  <div className="h-4 w-4 animate-spin rounded-full border-2 border-white border-t-transparent" />
                ) : (
                  <Save className="h-4 w-4" />
                )}
                Save Changes
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
}
