"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { motion } from "framer-motion";
import {
  Bell,
  Send,
  Sparkles,
  FileText,
  Database,
  Zap,
  Compass,
  LogOut,
  Building2,
  TrendingUp,
  Award,
  CheckCircle2,
  BookOpen,
  Pin,
} from "lucide-react";
import { api, AgentResponse, AnnouncementItem, CampusStats } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Sheet, SheetContent, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { ScrollArea } from "@/components/ui/scroll-area";

interface ChatTurn {
  role: "user" | "assistant";
  content: string;
  meta?: AgentResponse;
}

const STARTER_PROMPTS = [
  "Am I eligible for Microsoft based on my CGPA and branch, and what are the interview rounds?",
  "Compare Barclays CTC with the TPO Dream to Super Dream 1.5x upgrade policy.",
  "Which companies in the database allow E&TC students with zero active backlogs?",
  "What questions were asked to the 2024 E&TC alumni during the Oracle OCI interview?",
];

export default function StudentWorkspace() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [announcements, setAnnouncements] = useState<AnnouncementItem[]>([]);
  const [stats, setStats] = useState<CampusStats | null>(null);

  // Copilot Chat State
  const [query, setQuery] = useState("");
  const [messages, setMessages] = useState<ChatTurn[]>([
    {
      role: "assistant",
      content:
        "Welcome to your Campus Placement Copilot. Ask me anything about company eligibility, CTC breakdowns, past alumni interview experiences, or TPO placement rules.",
    },
  ]);
  const [asking, setAsking] = useState(false);

  // Personalized Career & Resume Roadmap State
  const [targetRole, setTargetRole] = useState("SDE-1 / Product Backend Engineer");
  const [currentSkills, setCurrentSkills] = useState("Python, FastAPI, PostgreSQL, C++, Data Structures");
  const [resumeSummary, setResumeSummary] = useState(
    "Built an Agentic Placement Guidance System with FastAPI & FAISS; solved 180 DSA problems on LeetCode."
  );
  const [roadmapResult, setRoadmapResult] = useState<string>("");
  const [generatingRoadmap, setGeneratingRoadmap] = useState(false);

  useEffect(() => {
    const token = localStorage.getItem("placement_token");
    if (!token) {
      router.replace("/login");
      return;
    }
    setEmail(localStorage.getItem("placement_email") || "student@college.edu");

    // Fetch live TPO broadcasts & campus placement stats
    api.get("/announcements/").then((res) => setAnnouncements(res.data)).catch(() => {});
    api.get("/announcements/campus-stats").then((res) => setStats(res.data)).catch(() => {});
  }, [router]);

  const handleAsk = async (promptText?: string) => {
    const finalQuery = (promptText ?? query).trim();
    if (!finalQuery || asking) return;

    setMessages((prev) => [...prev, { role: "user", content: finalQuery }]);
    setQuery("");
    setAsking(true);

    try {
      const res = await api.post<AgentResponse>("/guidance/agent-ask", {
        query: finalQuery,
        top_k: 3,
        use_cache: true,
        cache_threshold: 0.78,
      });
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: res.data.answer, meta: res.data },
      ]);
    } catch (err: any) {
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: err?.response?.data?.detail || "Unable to reach the placement agent. Ensure FastAPI is running.",
        },
      ]);
    } finally {
      setAsking(false);
    }
  };

  const handleGenerateRoadmap = async (e: React.FormEvent) => {
    e.preventDefault();
    setGeneratingRoadmap(true);
    try {
      const res = await api.post("/guidance/career-roadmap", {
        target_role: targetRole,
        current_skills: currentSkills,
        resume_summary: resumeSummary,
      });
      setRoadmapResult(res.data.answer);
    } catch (err: any) {
      setRoadmapResult("Failed to generate roadmap. Please verify your backend connection.");
    } finally {
      setGeneratingRoadmap(false);
    }
  };

  const logout = () => {
    localStorage.clear();
    router.push("/login");
  };

  const pinnedNotice = announcements.find((a) => a.is_pinned) || announcements[0];

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col">
      {/* 1. Top Live TPO Broadcast Ticker */}
      <div className="bg-indigo-950/90 border-b border-indigo-500/30 px-4 py-2.5">
        <div className="max-w-7xl mx-auto flex items-center justify-between gap-4">
          <div className="flex items-center gap-2.5 overflow-hidden">
            <Badge className="bg-amber-500 text-slate-950 font-semibold shrink-0">
              TPO LIVE NOTICE
            </Badge>
            <p className="text-xs sm:text-sm text-indigo-100 truncate">
              {pinnedNotice
                ? `${pinnedNotice.title}: ${pinnedNotice.message}`
                : "All placement drives & TPO policy circulars are active. Click Notices to view updates."}
            </p>
          </div>

          <Sheet>
            <SheetTrigger
              render={
                <Button variant="outline" size="sm" className="border-indigo-400/40 bg-indigo-900/40 text-indigo-100 hover:bg-indigo-800 shrink-0" />
              }
            >
              <Bell className="h-3.5 w-3.5 mr-1.5 text-amber-400" />
              Notices ({announcements.length})
            </SheetTrigger>
            <SheetContent className="bg-slate-900 border-slate-800 text-slate-100 w-full sm:max-w-md">
              <SheetHeader>
                <SheetTitle className="text-slate-100 flex items-center gap-2">
                  <Bell className="h-4 w-4 text-amber-400" />
                  Official TPO Broadcast Feed
                </SheetTitle>
              </SheetHeader>
              <ScrollArea className="h-[82vh] mt-4 pr-3">
                <div className="space-y-3">
                  {announcements.length === 0 ? (
                    <p className="text-sm text-slate-400">No broadcasts posted by TPO Admin yet.</p>
                  ) : (
                    announcements.map((item) => (
                      <div
                        key={item.id}
                        className="p-3.5 rounded-lg bg-slate-950 border border-slate-800 space-y-1.5"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <Badge variant="secondary" className="text-[11px] bg-indigo-500/20 text-indigo-300">
                            {item.category}
                          </Badge>
                          {item.is_pinned && (
                            <span className="text-[11px] text-amber-400 flex items-center gap-1">
                              <Pin className="h-3 w-3" /> Pinned
                            </span>
                          )}
                        </div>
                        <h4 className="font-semibold text-sm text-slate-100">{item.title}</h4>
                        <p className="text-xs text-slate-300 leading-relaxed">{item.message}</p>
                        <p className="text-[10px] text-slate-500">
                          {new Date(item.created_at).toLocaleString()}
                        </p>
                      </div>
                    ))
                  )}
                </div>
              </ScrollArea>
            </SheetContent>
          </Sheet>
        </div>
      </div>

      {/* 2. Main Header */}
      <header className="border-b border-slate-800/90 bg-slate-950/80 backdrop-blur sticky top-0 z-20">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-3.5 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="h-8 w-8 rounded-lg bg-indigo-600 flex items-center justify-center">
              <Sparkles className="h-4 w-4 text-white" />
            </div>
            <div>
              <h1 className="font-bold text-base tracking-tight">PlaceMentor Student Hub</h1>
              <p className="text-[11px] text-slate-400">{email}</p>
            </div>
          </div>

          <Button variant="ghost" size="sm" onClick={logout} className="text-slate-400 hover:text-white">
            <LogOut className="h-4 w-4 mr-1.5" /> Sign Out
          </Button>
        </div>
      </header>

      {/* 3. Campus Placement Pulse Strip */}
      <main className="max-w-7xl w-full mx-auto px-4 sm:px-6 py-6 space-y-6 flex-1">
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3.5">
          <Card className="bg-slate-900/70 border-slate-800 text-slate-100">
            <CardContent className="p-4 flex items-center justify-between">
              <div>
                <p className="text-xs text-slate-400">Highest Campus CTC</p>
                <p className="text-2xl font-bold text-emerald-400 mt-0.5">
                  {stats ? `${stats.highest_ctc_lpa} LPA` : "51.03 LPA"}
                </p>
              </div>
              <TrendingUp className="h-7 w-7 text-emerald-500/40" />
            </CardContent>
          </Card>

          <Card className="bg-slate-900/70 border-slate-800 text-slate-100">
            <CardContent className="p-4 flex items-center justify-between">
              <div>
                <p className="text-xs text-slate-400">Average Package</p>
                <p className="text-2xl font-bold text-indigo-400 mt-0.5">
                  {stats ? `${stats.average_ctc_lpa} LPA` : "25.94 LPA"}
                </p>
              </div>
              <Award className="h-7 w-7 text-indigo-500/40" />
            </CardContent>
          </Card>

          <Card className="bg-slate-900/70 border-slate-800 text-slate-100">
            <CardContent className="p-4 flex items-center justify-between">
              <div>
                <p className="text-xs text-slate-400">Registered Recruiters</p>
                <p className="text-2xl font-bold text-slate-100 mt-0.5">
                  {stats ? stats.total_companies : 7}
                </p>
              </div>
              <Building2 className="h-7 w-7 text-slate-500/40" />
            </CardContent>
          </Card>

          <Card className="bg-slate-900/70 border-slate-800 text-slate-100">
            <CardContent className="p-4 flex items-center justify-between">
              <div>
                <p className="text-xs text-slate-400">Super Dream Drives</p>
                <p className="text-2xl font-bold text-amber-400 mt-0.5">
                  {stats ? stats.super_dream_drives : 5}
                </p>
              </div>
              <CheckCircle2 className="h-7 w-7 text-amber-500/40" />
            </CardContent>
          </Card>
        </div>

        {/* 4. Mode Switcher: AI Placement Copilot vs. Personalized Career & Resume Studio */}
        <Tabs defaultValue="copilot" className="space-y-4">
          <TabsList className="bg-slate-900 border border-slate-800 p-1">
            <TabsTrigger value="copilot" className="data-[state=active]:bg-indigo-600 data-[state=active]:text-white">
              <Sparkles className="h-4 w-4 mr-2" />
              AI Placement Copilot
            </TabsTrigger>
            <TabsTrigger value="roadmap" className="data-[state=active]:bg-indigo-600 data-[state=active]:text-white">
              <Compass className="h-4 w-4 mr-2" />
              Personal Resume &amp; Roadmap Studio
            </TabsTrigger>
          </TabsList>

          {/* TAB A: Hybrid AI Copilot */}
          <TabsContent value="copilot" className="space-y-4">
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              {/* Main Chat Stream */}
              <Card className="lg:col-span-2 bg-slate-900/80 border-slate-800 text-slate-100 flex flex-col h-[560px]">
                <CardHeader className="border-b border-slate-800 py-3.5 px-5">
                  <CardTitle className="text-base flex items-center justify-between">
                    <span>Ask Placement Mentor (Hybrid SQL + RAG Agent)</span>
                    <Badge variant="outline" className="text-[11px] border-emerald-500/40 text-emerald-300">
                      Grounded Mode
                    </Badge>
                  </CardTitle>
                </CardHeader>

                <ScrollArea className="flex-1 p-5">
                  <div className="space-y-4">
                    {messages.map((m, idx) => (
                      <motion.div
                        key={idx}
                        initial={{ opacity: 0, y: 6 }}
                        animate={{ opacity: 1, y: 0 }}
                        className={`flex flex-col ${m.role === "user" ? "items-end" : "items-start"}`}
                      >
                        <div
                          className={`max-w-[88%] rounded-2xl px-4 py-3 text-sm leading-relaxed whitespace-pre-wrap ${
                            m.role === "user"
                              ? "bg-indigo-600 text-white"
                              : "bg-slate-950 border border-slate-800 text-slate-200"
                          }`}
                        >
                          {m.content}

                          {/* Execution Telemetry & Source Citations */}
                          {m.meta && (
                            <div className="mt-3 pt-2.5 border-t border-slate-800/90 space-y-2">
                              <div className="flex flex-wrap items-center gap-1.5">
                                <Badge className="bg-indigo-500/20 text-indigo-300 text-[10px]">
                                  <Database className="h-2.5 w-2.5 mr-1" />
                                  {m.meta.selected_tool}
                                </Badge>
                                {m.meta.cache_hit && (
                                  <Badge className="bg-emerald-500/20 text-emerald-300 text-[10px]">
                                    <Zap className="h-2.5 w-2.5 mr-1" />
                                    Semantic Cache Hit
                                  </Badge>
                                )}
                                <span className="text-[11px] text-slate-500">
                                  {m.meta.latency_sec.toFixed(2)}s
                                </span>
                              </div>

                              {m.meta.retrieved_chunks.length > 0 && (
                                <div className="flex flex-wrap gap-1.5">
                                  {m.meta.retrieved_chunks.map((c) => (
                                    <span
                                      key={c.chunk_id}
                                      className="inline-flex items-center gap-1 text-[10px] px-2 py-0.5 rounded bg-slate-900 text-slate-400 border border-slate-800"
                                    >
                                      <FileText className="h-2.5 w-2.5 text-indigo-400" />
                                      {c.source_doc} (p.{c.page})
                                    </span>
                                  ))}
                                </div>
                              )}
                            </div>
                          )}
                        </div>
                      </motion.div>
                    ))}
                    {asking && (
                      <div className="text-xs text-slate-400 animate-pulse">
                        Routing query across PostgreSQL &amp; FAISS placement index...
                      </div>
                    )}
                  </div>
                </ScrollArea>

                <div className="p-3.5 border-t border-slate-800 flex gap-2">
                  <Input
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                    onKeyDown={(e) => e.key === "Enter" && handleAsk()}
                    placeholder="Ask about eligibility, packages, interview rounds, or TPO rules..."
                    className="bg-slate-950 border-slate-800 text-slate-100"
                  />
                  <Button onClick={() => handleAsk()} disabled={asking} className="bg-indigo-600 hover:bg-indigo-500">
                    <Send className="h-4 w-4" />
                  </Button>
                </div>
              </Card>

              {/* Right Quick-Prompt Launcher */}
              <Card className="bg-slate-900/60 border-slate-800 text-slate-100 h-fit">
                <CardHeader>
                  <CardTitle className="text-sm flex items-center gap-2">
                    <BookOpen className="h-4 w-4 text-indigo-400" />
                    Instant Queries
                  </CardTitle>
                  <CardDescription className="text-xs text-slate-400">
                    One-click prompts combining your live student database profile with TPO brochures.
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-2.5">
                  {STARTER_PROMPTS.map((p, i) => (
                    <button
                      key={i}
                      onClick={() => handleAsk(p)}
                      className="w-full text-left p-3 rounded-lg bg-slate-950 hover:bg-slate-800/80 border border-slate-800 text-xs text-slate-300 leading-relaxed transition"
                    >
                      {p}
                    </button>
                  ))}
                </CardContent>
              </Card>
            </div>
          </TabsContent>

          {/* TAB B: Personalized Career & Resume Roadmap Studio */}
          <TabsContent value="roadmap">
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
              <Card className="lg:col-span-5 bg-slate-900/80 border-slate-800 text-slate-100 h-fit">
                <CardHeader>
                  <CardTitle className="text-base">Personal Resume &amp; Career Studio</CardTitle>
                  <CardDescription className="text-xs text-slate-400">
                    Get a tailored resume critique and 4-week preparation roadmap aligned with your CGPA, branch, and target companies.
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  <form onSubmit={handleGenerateRoadmap} className="space-y-4">
                    <div className="space-y-1.5">
                      <label className="text-xs font-medium text-slate-300">Target Role / Company Tier</label>
                      <Input
                        value={targetRole}
                        onChange={(e) => setTargetRole(e.target.value)}
                        className="bg-slate-950 border-slate-800 text-slate-100"
                      />
                    </div>

                    <div className="space-y-1.5">
                      <label className="text-xs font-medium text-slate-300">Current Technical Skills</label>
                      <Input
                        value={currentSkills}
                        onChange={(e) => setCurrentSkills(e.target.value)}
                        className="bg-slate-950 border-slate-800 text-slate-100"
                      />
                    </div>

                    <div className="space-y-1.5">
                      <label className="text-xs font-medium text-slate-300">
                        Resume Summary / Key Projects / DSA Progress
                      </label>
                      <Textarea
                        rows={4}
                        value={resumeSummary}
                        onChange={(e) => setResumeSummary(e.target.value)}
                        className="bg-slate-950 border-slate-800 text-slate-100"
                      />
                    </div>

                    <Button
                      type="submit"
                      disabled={generatingRoadmap}
                      className="w-full bg-indigo-600 hover:bg-indigo-500 text-white"
                    >
                      {generatingRoadmap ? "Analyzing Profile & Building Roadmap..." : "Generate Personal Roadmap"}
                    </Button>
                  </form>
                </CardContent>
              </Card>

              <Card className="lg:col-span-7 bg-slate-900/80 border-slate-800 text-slate-100 min-h-[420px]">
                <CardHeader className="border-b border-slate-800">
                  <CardTitle className="text-base">Tailored Mentorship Blueprint</CardTitle>
                </CardHeader>
                <CardContent className="p-5">
                  {roadmapResult ? (
                    <div className="prose prose-invert max-w-none text-sm leading-relaxed whitespace-pre-wrap text-slate-200">
                      {roadmapResult}
                    </div>
                  ) : (
                    <div className="h-64 flex flex-col items-center justify-center text-center text-slate-500 space-y-2">
                      <Compass className="h-8 w-8 text-slate-700" />
                      <p className="text-sm">
                        Fill in your target role and project highlights on the left to generate your custom placement roadmap.
                      </p>
                    </div>
                  )}
                </CardContent>
              </Card>
            </div>
          </TabsContent>
        </Tabs>
      </main>
    </div>
  );
}