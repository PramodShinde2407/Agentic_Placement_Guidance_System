"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";

export default function Home() {
  const router = useRouter();

  useEffect(() => {
    const token = localStorage.getItem("placement_token");
    const role = localStorage.getItem("placement_role");
    if (!token) {
      router.replace("/login");
    } else if (role === "admin") {
      router.replace("/admin");
    } else {
      router.replace("/student");
    }
  }, [router]);

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-950 text-slate-300">
      <p className="text-sm tracking-wide animate-pulse">Initializing Campus Placement Hub...</p>
    </div>
  );
}