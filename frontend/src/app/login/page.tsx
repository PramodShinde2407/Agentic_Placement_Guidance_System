"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { motion } from "framer-motion";
import { GraduationCap, ShieldCheck, Sparkles, ArrowRight } from "lucide-react";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";

export default function LoginPage() {
  const router = useRouter();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [role, setRole] = useState<"student" | "admin">("student");
  const [email, setEmail] = useState("test_student@pict.edu");
  const [password, setPassword] = useState("TestPassword@123");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError("");

    try {
      if (mode === "register") {
        await api.post("/auth/register", { email, password, role });
      }
      const res = await api.post("/auth/login", { email, password });
      const { access_token, role: serverRole } = res.data;
      const effectiveRole = serverRole || role;

      localStorage.setItem("placement_token", access_token);
      localStorage.setItem("placement_role", effectiveRole);
      localStorage.setItem("placement_email", email);

      router.push(effectiveRole === "admin" ? "/admin" : "/student");
    } catch (err: any) {
      setError(err?.response?.data?.detail || "Authentication failed. Check credentials and FastAPI server.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col lg:flex-row">
      {/* Left Brand Showcase */}
      <div className="lg:w-1/2 p-8 lg:p-16 flex flex-col justify-between bg-gradient-to-br from-slate-900 via-indigo-950/60 to-slate-950 border-b lg:border-b-0 lg:border-r border-slate-800">
        <div className="flex items-center gap-2.5">
          <div className="h-9 w-9 rounded-lg bg-indigo-600 flex items-center justify-center">
            <Sparkles className="h-5 w-5 text-white" />
          </div>
          <span className="font-semibold tracking-tight text-lg">PlaceMentor AI</span>
        </div>

        <motion.div
          initial={{ opacity: 0, y: 14 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.45 }}
          className="my-12 space-y-5"
        >
          <span className="inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-medium bg-indigo-500/15 text-indigo-300 border border-indigo-500/30">
            Hybrid RAG + Live SQL Placement Copilot
          </span>
          <h1 className="text-3xl lg:text-5xl font-bold tracking-tight leading-tight">
            One unified command hub for campus placements.
          </h1>
          <p className="text-slate-400 text-base max-w-lg leading-relaxed">
            Query verified company eligibility criteria, receive live TPO announcements in real time, and generate personalized resume &amp; interview roadmaps backed by institutional records.
          </p>
        </motion.div>

        <div className="grid grid-cols-3 gap-4 pt-6 border-t border-slate-800/80 text-xs text-slate-400">
          <div>
            <p className="text-slate-100 font-semibold text-sm">Zero-Hallucination</p>
            <p>Grounded in TPO PDFs</p>
          </div>
          <div>
            <p className="text-slate-100 font-semibold text-sm">Live Eligibility</p>
            <p>Direct PostgreSQL checks</p>
          </div>
          <div>
            <p className="text-slate-100 font-semibold text-sm">Instant Notices</p>
            <p>Unified TPO broadcasts</p>
          </div>
        </div>
      </div>

      {/* Right Auth Form */}
      <div className="lg:w-1/2 flex items-center justify-center p-6 lg:p-16">
        <Card className="w-full max-w-md bg-slate-900/90 border-slate-800 text-slate-100 shadow-2xl">
          <CardHeader className="space-y-3">
            <div className="flex justify-between items-center">
              <CardTitle className="text-2xl font-bold">
                {mode === "login" ? "Welcome back" : "Create account"}
              </CardTitle>
              <Tabs value={mode} onValueChange={(v) => setMode(v as "login" | "register")}>
                <TabsList className="bg-slate-800">
                  <TabsTrigger value="login">Sign In</TabsTrigger>
                  <TabsTrigger value="register">Register</TabsTrigger>
                </TabsList>
              </Tabs>
            </div>
            <CardDescription className="text-slate-400">
              Select your workspace role to continue.
            </CardDescription>
          </CardHeader>

          <CardContent>
            <form onSubmit={handleSubmit} className="space-y-4">
              {/* Role Switcher */}
              <div className="grid grid-cols-2 gap-3">
                <button
                  type="button"
                  onClick={() => setRole("student")}
                  className={`flex items-center justify-center gap-2 p-3 rounded-lg border text-sm font-medium transition ${
                    role === "student"
                      ? "bg-indigo-600/20 border-indigo-500 text-indigo-200"
                      : "bg-slate-950 border-slate-800 text-slate-400 hover:border-slate-700"
                  }`}
                >
                  <GraduationCap className="h-4 w-4" />
                  Student
                </button>
                <button
                  type="button"
                  onClick={() => setRole("admin")}
                  className={`flex items-center justify-center gap-2 p-3 rounded-lg border text-sm font-medium transition ${
                    role === "admin"
                      ? "bg-amber-500/20 border-amber-500 text-amber-200"
                      : "bg-slate-950 border-slate-800 text-slate-400 hover:border-slate-700"
                  }`}
                >
                  <ShieldCheck className="h-4 w-4" />
                  TPO Admin
                </button>
              </div>

              <div className="space-y-1.5">
                <label className="text-xs font-medium text-slate-300">College Email</label>
                <Input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="bg-slate-950 border-slate-800 text-slate-100"
                  placeholder="you@college.edu"
                />
              </div>

              <div className="space-y-1.5">
                <label className="text-xs font-medium text-slate-300">Password</label>
                <Input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="bg-slate-950 border-slate-800 text-slate-100"
                  placeholder="••••••••"
                />
              </div>

              {error && (
                <p className="text-xs text-red-400 bg-red-950/50 border border-red-900 rounded-md p-2.5">
                  {error}
                </p>
              )}

              <Button
                type="submit"
                disabled={loading}
                className="w-full bg-indigo-600 hover:bg-indigo-500 text-white font-medium"
              >
                {loading ? "Authenticating..." : mode === "login" ? "Enter Workspace" : "Register & Enter"}
                <ArrowRight className="ml-2 h-4 w-4" />
              </Button>
            </form>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}