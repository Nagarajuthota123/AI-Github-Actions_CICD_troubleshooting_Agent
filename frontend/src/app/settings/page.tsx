"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import { StatusBadge } from "@/components/StatusBadge";
import { useHealthCheck } from "@/hooks/useHealthCheck";
import {
  useLLMSettings,
  useTestLLMConnection,
  useUpdateLLMSettings,
} from "@/hooks/useLLMSettings";
import type { LLMProviderInfo } from "@/types/llm";
import { formatFriendlyError } from "@/utils/errors";

export default function LLMSettingsPage() {
  const healthQuery = useHealthCheck();
  const settingsQuery = useLLMSettings();
  const updateMutation = useUpdateLLMSettings();
  const testMutation = useTestLLMConnection();

  const [provider, setProvider] = useState("ollama");
  const [model, setModel] = useState("");
  const [baseUrl, setBaseUrl] = useState("");
  const [temperature, setTemperature] = useState(0.1);
  const [maxTokens, setMaxTokens] = useState(2048);
  const [initialized, setInitialized] = useState(false);

  useEffect(() => {
    if (settingsQuery.data && !initialized) {
      const { active } = settingsQuery.data;
      setProvider(active.provider);
      setModel(active.model);
      setBaseUrl(active.base_url ?? "");
      setTemperature(active.temperature);
      setMaxTokens(active.max_tokens);
      setInitialized(true);
    }
  }, [settingsQuery.data, initialized]);

  const providers = settingsQuery.data?.providers ?? [];

  const selectedProvider: LLMProviderInfo | null = useMemo(
    () => providers.find((item) => item.id === provider) ?? null,
    [providers, provider],
  );

  function handleProviderChange(nextId: string) {
    setProvider(nextId);
    updateMutation.reset();
    testMutation.reset();

    const spec = providers.find((item) => item.id === nextId);
    if (!spec) {
      return;
    }
    const active = settingsQuery.data?.active;
    if (active && active.provider === nextId) {
      setModel(active.model);
      setBaseUrl(active.base_url ?? spec.default_base_url);
    } else {
      setModel(spec.default_model);
      setBaseUrl(spec.default_base_url);
    }
  }

  function buildPayload() {
    return {
      provider,
      model: model.trim(),
      base_url: selectedProvider?.supports_base_url
        ? baseUrl.trim() || null
        : null,
      temperature,
      max_tokens: maxTokens,
    };
  }

  function handleTestConnection() {
    updateMutation.reset();
    testMutation.mutate(buildPayload());
  }

  function handleSave(event: React.FormEvent) {
    event.preventDefault();
    testMutation.reset();
    updateMutation.mutate(buildPayload());
  }

  const isHealthy = healthQuery.data?.status === "healthy";
  const statusTone = healthQuery.isError
    ? "offline"
    : healthQuery.isLoading || !isHealthy
      ? "pending"
      : "ready";
  const statusLabel = healthQuery.isError
    ? "Backend Unreachable"
    : healthQuery.isLoading
      ? "Checking System..."
      : isHealthy
        ? "System Ready"
        : "System Initializing";

  return (
    <div className="min-h-screen bg-[#0b1120] text-slate-200">
      <header className="border-b border-slate-800/90 bg-[#0d1424]/90 backdrop-blur">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-4 px-6 py-5">
          <div>
            <h1 className="text-xl font-semibold tracking-tight text-slate-50 sm:text-2xl">
              LLM Provider Settings
            </h1>
            <p className="mt-1 text-sm text-slate-400">
              Select the active AI provider and model. All API keys are managed
              securely in the backend <code className="text-slate-300">.env</code>{" "}
              file.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <StatusBadge label={statusLabel} tone={statusTone} />
            <Link
              href="/"
              className="rounded-lg border border-slate-700 bg-slate-800/80 px-4 py-2 text-xs font-medium text-slate-200 transition hover:bg-slate-700"
            >
              ← Back to Dashboard
            </Link>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-5xl space-y-6 px-6 py-8">
        {settingsQuery.isLoading && (
          <div className="rounded-2xl border border-slate-800 bg-[#111827] p-6 text-sm text-slate-400">
            Loading LLM provider configuration...
          </div>
        )}

        {settingsQuery.isError && (
          <div className="rounded-2xl border border-amber-500/30 bg-amber-500/10 p-6 text-sm text-amber-200">
            {formatFriendlyError(settingsQuery.error, "general")}
          </div>
        )}

        {settingsQuery.data && (
          <form
            onSubmit={handleSave}
            className="rounded-2xl border border-slate-800 bg-[#111827] p-6 shadow-xl shadow-black/20 sm:p-8"
          >
            {/* Security notice */}
            <div className="mb-6 rounded-xl border border-sky-500/25 bg-sky-500/[0.07] px-4 py-3 text-xs text-sky-200">
              API keys are never entered in the browser, stored in the database,
              or returned by the API. Configure{" "}
              <code className="font-mono text-sky-100">GEMINI_API_KEY</code>,{" "}
              <code className="font-mono text-sky-100">ANTHROPIC_API_KEY</code>,{" "}
              <code className="font-mono text-sky-100">OPENAI_API_KEY</code>,{" "}
              <code className="font-mono text-sky-100">GROQ_API_KEY</code>, or{" "}
              <code className="font-mono text-sky-100">OPENROUTER_API_KEY</code>{" "}
              in your backend <code className="font-mono text-sky-100">.env</code>{" "}
              file.
            </div>

            {/* Provider cards */}
            <div>
              <label className="block text-xs font-semibold uppercase tracking-wide text-slate-400">
                1. AI Provider
              </label>
              <div className="mt-2.5 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                {providers.map((item) => {
                  const isSelected = provider === item.id;
                  const keyReady = item.api_key_configured;
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => handleProviderChange(item.id)}
                      className={`rounded-xl border p-3.5 text-left transition ${
                        isSelected
                          ? "border-sky-500 bg-sky-500/10 ring-1 ring-sky-500/40"
                          : "border-slate-800 bg-[#0b1120]/70 hover:border-slate-700"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-sm font-semibold text-slate-100">
                          {item.label}
                        </span>
                        {item.id === settingsQuery.data.active.provider && (
                          <span className="rounded-full bg-emerald-500/15 px-2 py-0.5 text-[10px] font-semibold text-emerald-300">
                            Active
                          </span>
                        )}
                      </div>

                      <p className="mt-1.5 text-[11px]">
                        {!item.requires_api_key ? (
                          <span className="text-slate-400">
                            {item.env_key_name
                              ? keyReady
                                ? `${item.env_key_name} set in .env`
                                : "No API key required (optional)"
                              : "Local inference (no API key)"}
                          </span>
                        ) : keyReady ? (
                          <span className="text-emerald-300">
                            ✓ {item.env_key_name} configured
                          </span>
                        ) : (
                          <span className="text-amber-300">
                            ! {item.env_key_name} missing in .env
                          </span>
                        )}
                      </p>
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Model & Base URL */}
            <div className="mt-6 grid gap-5 md:grid-cols-2">
              <div>
                <label
                  htmlFor="llm-model"
                  className="block text-xs font-semibold uppercase tracking-wide text-slate-400"
                >
                  2. Model Name
                </label>
                <input
                  id="llm-model"
                  type="text"
                  value={model}
                  onChange={(e) => {
                    setModel(e.target.value);
                    updateMutation.reset();
                    testMutation.reset();
                  }}
                  placeholder={selectedProvider?.default_model || "Enter model name"}
                  required
                  className="mt-1.5 block w-full rounded-lg border border-slate-700 bg-[#0b1120] px-3 py-2.5 text-sm text-slate-100 placeholder:text-slate-500 focus:border-sky-500 focus:outline-none focus:ring-2 focus:ring-sky-500/20"
                />

                {selectedProvider && selectedProvider.suggested_models.length > 0 && (
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {selectedProvider.suggested_models.map((suggested) => (
                      <button
                        key={suggested}
                        type="button"
                        onClick={() => {
                          setModel(suggested);
                          updateMutation.reset();
                          testMutation.reset();
                        }}
                        className={`rounded-md border px-2 py-0.5 font-mono text-[11px] transition ${
                          model === suggested
                            ? "border-sky-500/60 bg-sky-500/15 text-sky-200"
                            : "border-slate-700 bg-slate-800/70 text-slate-400 hover:text-slate-200"
                        }`}
                      >
                        {suggested}
                      </button>
                    ))}
                  </div>
                )}
              </div>

              {selectedProvider?.supports_base_url ? (
                <div>
                  <label
                    htmlFor="llm-base-url"
                    className="block text-xs font-semibold uppercase tracking-wide text-slate-400"
                  >
                    3. Base URL
                  </label>
                  <input
                    id="llm-base-url"
                    type="url"
                    value={baseUrl}
                    onChange={(e) => {
                      setBaseUrl(e.target.value);
                      updateMutation.reset();
                      testMutation.reset();
                    }}
                    placeholder={
                      selectedProvider.default_base_url ||
                      "https://api.example.com/v1"
                    }
                    required={provider === "custom"}
                    className="mt-1.5 block w-full rounded-lg border border-slate-700 bg-[#0b1120] px-3 py-2.5 text-sm text-slate-100 placeholder:text-slate-500 focus:border-sky-500 focus:outline-none focus:ring-2 focus:ring-sky-500/20"
                  />
                  <p className="mt-1.5 text-[11px] text-slate-500">
                    Default:{" "}
                    <span className="font-mono">
                      {selectedProvider.default_base_url || "Custom endpoint required"}
                    </span>
                  </p>
                </div>
              ) : (
                <div>
                  <span className="block text-xs font-semibold uppercase tracking-wide text-slate-400">
                    3. Provider Endpoint
                  </span>
                  <div className="mt-1.5 rounded-lg border border-slate-800 bg-[#0b1120]/70 px-3 py-2.5 font-mono text-xs text-slate-400">
                    {selectedProvider?.default_base_url || "Managed endpoint"}
                  </div>
                </div>
              )}
            </div>

            {/* Temperature & Max Tokens */}
            <div className="mt-6 grid gap-5 md:grid-cols-2">
              <div>
                <div className="flex items-center justify-between">
                  <label
                    htmlFor="llm-temperature"
                    className="text-xs font-semibold uppercase tracking-wide text-slate-400"
                  >
                    4. Temperature
                  </label>
                  <span className="font-mono text-xs text-sky-300">
                    {temperature.toFixed(2)}
                  </span>
                </div>
                <input
                  id="llm-temperature"
                  type="range"
                  min={0}
                  max={2}
                  step={0.05}
                  value={temperature}
                  onChange={(e) => {
                    setTemperature(Number(e.target.value));
                    updateMutation.reset();
                  }}
                  className="mt-3 w-full accent-sky-500"
                />
                <div className="mt-1 flex justify-between text-[11px] text-slate-500">
                  <span>0.0 (Deterministic)</span>
                  <span>2.0 (Creative)</span>
                </div>
              </div>

              <div>
                <label
                  htmlFor="llm-max-tokens"
                  className="block text-xs font-semibold uppercase tracking-wide text-slate-400"
                >
                  5. Maximum Tokens
                </label>
                <input
                  id="llm-max-tokens"
                  type="number"
                  min={64}
                  max={16384}
                  step={64}
                  value={maxTokens}
                  onChange={(e) => {
                    setMaxTokens(Number(e.target.value));
                    updateMutation.reset();
                  }}
                  className="mt-1.5 block w-full rounded-lg border border-slate-700 bg-[#0b1120] px-3 py-2.5 text-sm text-slate-100 focus:border-sky-500 focus:outline-none focus:ring-2 focus:ring-sky-500/20"
                />
                <p className="mt-1 text-[11px] text-slate-500">
                  Allowed range: 64 – 16,384 tokens
                </p>
              </div>
            </div>

            {/* Test & Save Feedback */}
            {testMutation.data && (
              <div
                className={`mt-6 rounded-xl border px-4 py-3 text-xs ${
                  testMutation.data.ok
                    ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-200"
                    : "border-amber-500/30 bg-amber-500/10 text-amber-200"
                }`}
              >
                <p className="font-semibold">
                  {testMutation.data.ok
                    ? "Connection Test Passed"
                    : "Connection Test Failed"}
                </p>
                <p className="mt-1">{testMutation.data.message}</p>
              </div>
            )}

            {testMutation.isError && (
              <div className="mt-6 rounded-xl border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-xs text-amber-200">
                {formatFriendlyError(testMutation.error, "general")}
              </div>
            )}

            {updateMutation.isSuccess && (
              <div className="mt-6 rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-4 py-3 text-xs text-emerald-200">
                Saved active LLM configuration:{" "}
                <span className="font-mono font-semibold">
                  {updateMutation.data.active.provider} /{" "}
                  {updateMutation.data.active.model}
                </span>
                . Subsequent pipeline investigations will use this provider
                immediately without restarting the backend.
              </div>
            )}

            {updateMutation.isError && (
              <div className="mt-6 rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-xs text-rose-200">
                {formatFriendlyError(updateMutation.error, "general")}
              </div>
            )}

            {/* Actions */}
            <div className="mt-6 flex flex-wrap items-center justify-end gap-3 border-t border-slate-800 pt-5">
              <button
                type="button"
                onClick={handleTestConnection}
                disabled={testMutation.isPending || !model.trim()}
                className="rounded-lg border border-slate-700 bg-slate-800 px-4 py-2.5 text-xs font-semibold text-slate-100 transition hover:bg-slate-700 disabled:opacity-50"
              >
                {testMutation.isPending ? "Testing..." : "Test Connection"}
              </button>

              <button
                type="submit"
                disabled={updateMutation.isPending || !model.trim()}
                className="rounded-lg bg-sky-500 px-5 py-2.5 text-xs font-semibold text-slate-950 transition hover:bg-sky-400 disabled:opacity-50"
              >
                {updateMutation.isPending ? "Saving..." : "Save Selection"}
              </button>
            </div>
          </form>
        )}
      </main>
    </div>
  );
}
