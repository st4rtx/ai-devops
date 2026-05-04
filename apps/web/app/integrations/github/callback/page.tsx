"use client";

import { useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";

import { apiFetch } from "@/lib/api";

export default function GitHubCallbackPage() {
  const params = useSearchParams();
  const router = useRouter();
  const [status, setStatus] = useState<"loading" | "ok" | "error">("loading");
  const [message, setMessage] = useState<string>("Finalizing GitHub connection...");

  useEffect(() => {
    const code = params.get("code");
    const state = params.get("state");
    if (!code || !state) {
      setStatus("error");
      setMessage("Missing code/state.");
      return;
    }
    apiFetch("/v1/integrations/github/callback", {
      method: "POST",
      body: JSON.stringify({ code, state }),
    })
      .then(() => {
        setStatus("ok");
        setMessage("Connected. Redirecting...");
        setTimeout(() => router.push("/integrations/github"), 800);
      })
      .catch((err) => {
        setStatus("error");
        setMessage(err instanceof Error ? err.message : String(err));
      });
  }, [params, router]);

  return (
    <main className="mx-auto flex min-h-screen max-w-md items-center justify-center px-6 text-center">
      <div className="rounded-2xl border border-border bg-card p-8">
        <h1 className="text-xl font-semibold">
          {status === "loading" && "Connecting GitHub"}
          {status === "ok" && "All set"}
          {status === "error" && "Connection failed"}
        </h1>
        <p className="mt-2 text-sm text-muted-foreground">{message}</p>
      </div>
    </main>
  );
}
