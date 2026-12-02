import React, { useState, useEffect, useRef } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Play,
  Square,
  Sparkles,
  Layers,
  History,
  Key,
  AlertCircle,
  X,
} from 'lucide-react';

import PresetBar from './PresetBar.jsx';
import VariantCard from './VariantCard.jsx';
import JudgeScorecard from './JudgeScorecard.jsx';
import HistoryDrawer from './HistoryDrawer.jsx';
import BatchRunner from './BatchRunner.jsx';
import { WORKFLOW_PRESETS } from './presets.js';

const EASE = [0.16, 1, 0.3, 1];
const API_BASE = (import.meta.env.VITE_API_URL || '').replace(/\/$/, '');
const MAX_PROMPT_CHARS = 4000;
const SESSION_KEY_STORAGE = 'gemini_byok_api_key';

export default function App() {
  // Preset Selection & Visibility State
  const [showPresets, setShowPresets] = useState(true);
  const [activePresetId, setActivePresetId] = useState(WORKFLOW_PRESETS[0].id);
  const [customPresets, setCustomPresets] = useState(() => {
    try {
      const saved = localStorage.getItem('arena_custom_presets');
      return saved ? JSON.parse(saved) : [];
    } catch {
      return [];
    }
  });

  // Prompt & Variant Configuration State
  const [sharedPrompt, setSharedPrompt] = useState(WORKFLOW_PRESETS[0].sharedPrompt);
  const [configA, setConfigA] = useState(WORKFLOW_PRESETS[0].variantA);
  const [configB, setConfigB] = useState(WORKFLOW_PRESETS[0].variantB);

  // Streaming State
  const [isStreaming, setIsStreaming] = useState(false);
  const [outputA, setOutputA] = useState('');
  const [outputB, setOutputB] = useState('');
  const [statsA, setStatsA] = useState(null);
  const [statsB, setStatsB] = useState(null);
  const [errorA, setErrorA] = useState(null);
  const [errorB, setErrorB] = useState(null);
  const [globalError, setGlobalError] = useState(null);

  // Arena Modes (right above output cards)
  const [diffMode, setDiffMode] = useState(false);
  const [blindMode, setBlindMode] = useState(false);
  const [userVote, setUserVote] = useState(null);

  // Judge Scorecard State
  const [scorecard, setScorecard] = useState(null);
  const [evaluating, setEvaluating] = useState(false);

  // Drawers & Settings
  const [historyOpen, setHistoryOpen] = useState(false);
  const [batchOpen, setBatchOpen] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);

  // History Persistence
  const [history, setHistory] = useState(() => {
    try {
      const saved = localStorage.getItem('arena_history');
      return saved ? JSON.parse(saved) : [];
    } catch {
      return [];
    }
  });

  // API Key (sessionStorage only - BYOK) & Backend Health
  const [apiKey, setApiKey] = useState(() => {
    try {
      return sessionStorage.getItem(SESSION_KEY_STORAGE) || '';
    } catch {
      return '';
    }
  });
  const [hasServerKey, setHasServerKey] = useState(true);
  const [mockMode, setMockMode] = useState(false);

  const abortControllerRef = useRef(null);

  useEffect(() => {
    fetch(`${API_BASE}/api/health`)
      .then((res) => res.json())
      .then((data) => {
        setHasServerKey(data.has_api_key);
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    try {
      localStorage.setItem('arena_custom_presets', JSON.stringify(customPresets));
    } catch {}
  }, [customPresets]);

  useEffect(() => {
    try {
      localStorage.setItem('arena_history', JSON.stringify(history));
    } catch {}
  }, [history]);

  const handleSelectPreset = (preset) => {
    setActivePresetId(preset.id);
    setSharedPrompt(preset.sharedPrompt);
    setConfigA({ ...preset.variantA });
    setConfigB({ ...preset.variantB });
  };

  const handleSaveCustomPreset = (title, description) => {
    const newPreset = {
      id: `custom_${Date.now()}`,
      title,
      shortTitle: title,
      icon: '⚡',
      description,
      sharedPrompt,
      variantA: { ...configA },
      variantB: { ...configB },
      isCustom: true,
    };
    setCustomPresets((prev) => [newPreset, ...prev]);
    setActivePresetId(newPreset.id);
  };

  const handleDeleteCustomPreset = (presetId) => {
    setCustomPresets((prev) => prev.filter((p) => p.id !== presetId));
    if (activePresetId === presetId) {
      handleSelectPreset(WORKFLOW_PRESETS[0]);
    }
  };

  const normalizeVariantConfig = (cfg, fallbackName) => {
    const rawLimit = cfg?.target_word_limit;
    const parsedLimit =
      rawLimit !== null && rawLimit !== undefined && rawLimit !== '' && Number(rawLimit) > 0
        ? Math.min(10000, Math.max(1, parseInt(rawLimit, 10)))
        : null;
    const parsedTemp = Number(cfg?.temperature);

    return {
      name: cfg?.name || fallbackName,
      model: cfg?.model || 'gemini-3.5-flash-lite',
      persona: cfg?.persona || '',
      tone: cfg?.tone || 'Objective & Direct',
      output_format: cfg?.output_format || 'Bullet Points',
      target_word_limit: parsedLimit,
      temperature: Number.isFinite(parsedTemp) ? Math.min(1.5, Math.max(0.0, parsedTemp)) : 0.7,
      prompt: cfg?.prompt || '',
    };
  };

  // Multiplexed SSE Streaming via fetch + getReader() + TextDecoder
  const handleStartStream = async () => {
    if (!sharedPrompt.trim() && !configA.prompt.trim() && !configB.prompt.trim()) {
      setGlobalError('Please enter a prompt before running a comparison.');
      return;
    }

    if (sharedPrompt.length > MAX_PROMPT_CHARS) {
      setGlobalError(
        `Shared prompt exceeds the ${MAX_PROMPT_CHARS.toLocaleString()}-character limit (${sharedPrompt.length.toLocaleString()} characters).`
      );
      return;
    }

    setIsStreaming(true);
    setOutputA('');
    setOutputB('');
    setStatsA(null);
    setStatsB(null);
    setErrorA(null);
    setErrorB(null);
    setGlobalError(null);
    setUserVote(null);
    setScorecard(null);

    const controller = new AbortController();
    abortControllerRef.current = controller;

    const payload = {
      shared_prompt: sharedPrompt || '',
      variant_a: normalizeVariantConfig(configA, 'Variant A'),
      variant_b: normalizeVariantConfig(configB, 'Variant B'),
      mock_mode: Boolean(mockMode),
    };

    const requestHeaders = { 'Content-Type': 'application/json' };
    if (apiKey.trim()) {
      requestHeaders['X-Gemini-Api-Key'] = apiKey.trim();
    }

    let accA = '';
    let accB = '';
    let latestStatsA = null;
    let latestStatsB = null;

    try {
      const response = await fetch(`${API_BASE}/api/stream-compare`, {
        method: 'POST',
        headers: requestHeaders,
        body: JSON.stringify(payload),
        signal: controller.signal,
      });

      if (!response.ok) {
        let errorMessage = `HTTP ${response.status} (${response.statusText || 'Error'})`;
        const rawText = await response.text().catch(() => '');
        if (rawText && rawText.trim()) {
          try {
            const err = JSON.parse(rawText);
            if (Array.isArray(err.detail)) {
              errorMessage = err.detail.map((d) => d.msg || JSON.stringify(d)).join('; ');
            } else if (err.detail) {
              errorMessage = String(err.detail);
            } else if (err.error) {
              errorMessage = String(err.error);
            } else if (err.message) {
              errorMessage = String(err.message);
            } else {
              errorMessage = rawText.slice(0, 240);
            }
          } catch {
            errorMessage =
              response.status >= 500 && !rawText.includes('{')
                ? `Backend proxy error (HTTP ${response.status}): ${rawText.slice(0, 180)}`
                : rawText.slice(0, 240);
          }
        } else if (response.status >= 500) {
          errorMessage =
            'HTTP 500 Proxy Error: FastAPI backend is not reachable on http://127.0.0.1:8000. Ensure uvicorn is running.';
        }
        throw new Error(errorMessage);
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder('utf-8');
      let buffer = '';

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n\n');
        buffer = lines.pop() || '';

        for (const line of lines) {
          const trimmed = line.trim();
          if (trimmed.startsWith('data: ')) {
            const rawJson = trimmed.substring(6);
            try {
              const event = JSON.parse(rawJson);
              const { type, variant, text, metrics, message } = event;

              if (type === 'delta') {
                if (variant === 'A') {
                  accA += text;
                  setOutputA((prev) => prev + text);
                } else if (variant === 'B') {
                  accB += text;
                  setOutputB((prev) => prev + text);
                }
              } else if (type === 'metrics') {
                if (variant === 'A') {
                  latestStatsA = metrics;
                  setStatsA(metrics);
                } else if (variant === 'B') {
                  latestStatsB = metrics;
                  setStatsB(metrics);
                }
              } else if (type === 'error') {
                if (variant === 'A') setErrorA(message);
                else if (variant === 'B') setErrorB(message);
                else setGlobalError(message);
              }
            } catch {}
          }
        }
      }
    } catch (err) {
      if (err.name === 'AbortError') {
        setGlobalError('Comparison stopped.');
      } else {
        setGlobalError(err.message || 'Connection error occurred.');
      }
    } finally {
      setIsStreaming(false);
      abortControllerRef.current = null;

      if (accA.trim() && accB.trim()) {
        executeEvaluation(accA, accB, latestStatsA, latestStatsB);
      }
    }
  };

  const handleStopStream = () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
  };

  const executeEvaluation = async (
    textA = outputA,
    textB = outputB,
    resolvedStatsA = statsA,
    resolvedStatsB = statsB
  ) => {
    if (!textA.trim() || !textB.trim()) return;
    setEvaluating(true);

    try {
      const evalHeaders = { 'Content-Type': 'application/json' };
      if (apiKey.trim()) {
        evalHeaders['X-Gemini-Api-Key'] = apiKey.trim();
      }

      const response = await fetch(`${API_BASE}/api/evaluate`, {
        method: 'POST',
        headers: evalHeaders,
        body: JSON.stringify({
          prompt: sharedPrompt || '',
          output_a: textA,
          output_b: textB,
          config_a: normalizeVariantConfig(configA, 'Variant A'),
          config_b: normalizeVariantConfig(configB, 'Variant B'),
        }),
      });

      if (response.ok) {
        const card = await response.json();
        setScorecard(card);

        const newRun = {
          id: Date.now().toString(),
          timestamp: new Date().toISOString(),
          prompt: sharedPrompt,
          configA: { ...configA },
          configB: { ...configB },
          outputA: textA,
          outputB: textB,
          statsA: resolvedStatsA,
          statsB: resolvedStatsB,
          scorecard: card,
          vote: userVote,
        };

        setHistory((prev) => [newRun, ...prev.slice(0, 49)]);
      }
    } catch {}
    finally {
      setEvaluating(false);
    }
  };

  const handleVote = async (choice) => {
    setUserVote(choice);
    try {
      await fetch(`${API_BASE}/api/vote`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          winner: choice,
          timestamp: new Date().toISOString(),
        }),
      });
    } catch {}
  };

  const executeBatchStream = async (promptText, cA, cB, userKey, isMock) => {
    const payload = {
      shared_prompt: promptText || '',
      variant_a: normalizeVariantConfig(cA, 'Variant A'),
      variant_b: normalizeVariantConfig(cB, 'Variant B'),
      mock_mode: Boolean(isMock),
    };

    const headers = { 'Content-Type': 'application/json' };
    if (userKey && userKey.trim()) {
      headers['X-Gemini-Api-Key'] = userKey.trim();
    }

    const response = await fetch(`${API_BASE}/api/stream-compare`, {
      method: 'POST',
      headers,
      body: JSON.stringify(payload),
    });

    if (!response.ok) {
      throw new Error(`Batch stream failed with HTTP ${response.status}`);
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder('utf-8');
    let buffer = '';
    let tA = '';
    let tB = '';
    let sA = null;
    let sB = null;

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split('\n\n');
      buffer = lines.pop() || '';
      for (const line of lines) {
        if (line.trim().startsWith('data: ')) {
          try {
            const ev = JSON.parse(line.trim().substring(6));
            if (ev.type === 'delta') {
              if (ev.variant === 'A') tA += ev.text;
              if (ev.variant === 'B') tB += ev.text;
            } else if (ev.type === 'metrics') {
              if (ev.variant === 'A') sA = ev.metrics;
              if (ev.variant === 'B') sB = ev.metrics;
            }
          } catch {}
        }
      }
    }

    return { outputA: tA, outputB: tB, statsA: sA, statsB: sB };
  };

  const executeBatchEvaluate = async (promptText, tA, tB, cA, cB, userKey) => {
    const headers = { 'Content-Type': 'application/json' };
    if (userKey && userKey.trim()) {
      headers['X-Gemini-Api-Key'] = userKey.trim();
    }

    const response = await fetch(`${API_BASE}/api/evaluate`, {
      method: 'POST',
      headers,
      body: JSON.stringify({
        prompt: promptText || '',
        output_a: tA,
        output_b: tB,
        config_a: normalizeVariantConfig(cA, 'Variant A'),
        config_b: normalizeVariantConfig(cB, 'Variant B'),
      }),
    });
    return await response.json();
  };

  const handleLoadRun = (run) => {
    setSharedPrompt(run.prompt);
    setConfigA(run.configA);
    setConfigB(run.configB);
    setOutputA(run.outputA);
    setOutputB(run.outputB);
    setStatsA(run.statsA);
    setStatsB(run.statsB);
    setScorecard(run.scorecard);
    setUserVote(run.vote);
  };

  const handleSaveApiKey = (key) => {
    const trimmed = (key || '').trim();
    setApiKey(trimmed);
    try {
      if (trimmed) {
        sessionStorage.setItem(SESSION_KEY_STORAGE, trimmed);
      } else {
        sessionStorage.removeItem(SESSION_KEY_STORAGE);
      }
    } catch {}
    setSettingsOpen(false);
  };

  const handleClearApiKey = () => {
    setApiKey('');
    try {
      sessionStorage.removeItem(SESSION_KEY_STORAGE);
    } catch {}
  };

  return (
    <div className="min-h-screen bg-[#0B0D11] text-[#E6E8EC] flex flex-col font-sans">
      {/* Minimal Top Bar */}
      <header className="sticky top-0 z-40 h-14 bg-[#0B0D11]/85 backdrop-blur-md border-b border-white/[0.06]">
        <div className="max-w-6xl mx-auto h-full px-6 flex items-center justify-between gap-4">
          <h1 className="text-sm font-semibold tracking-[-0.015em] text-white whitespace-nowrap">
            AI Prompt &amp; Style Mixer Arena
          </h1>

          {/* Top Header Pills (Presets, Batch, History, API Key) */}
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setShowPresets(!showPresets)}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-medium border transition ${
                showPresets
                  ? 'bg-[#181C25] text-white border-white/[0.12]'
                  : 'bg-transparent text-slate-400 hover:text-white border-white/[0.06]'
              }`}
            >
              <Sparkles className="w-3.5 h-3.5" />
              <span>Presets</span>
            </button>

            <button
              type="button"
              onClick={() => setBatchOpen(true)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-medium text-slate-300 hover:text-white bg-transparent hover:bg-[#13161D] border border-white/[0.06] transition"
            >
              <Layers className="w-3.5 h-3.5" />
              <span>Batch</span>
            </button>

            <button
              type="button"
              onClick={() => setHistoryOpen(true)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-medium text-slate-300 hover:text-white bg-transparent hover:bg-[#13161D] border border-white/[0.06] transition"
            >
              <History className="w-3.5 h-3.5" />
              <span>History</span>
              {history.length > 0 && (
                <span className="text-[11px] text-slate-400 tabular-nums">({history.length})</span>
              )}
            </button>

            <button
              type="button"
              onClick={() => setSettingsOpen(true)}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-medium border transition ${
                apiKey
                  ? 'bg-emerald-500/10 text-emerald-300 border-emerald-500/30'
                  : 'bg-transparent text-slate-300 hover:text-white hover:bg-[#13161D] border-white/[0.06]'
              }`}
              title="Bring Your Own Gemini API Key (sessionStorage)"
            >
              <span>🔑 API Key</span>
              {apiKey && <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />}
            </button>
          </div>
        </div>
      </header>

      {/* Quiet Missing Key Banner */}
      {!apiKey && !hasServerKey && !mockMode && (
        <div className="bg-[#13161D] border-b border-white/[0.06] px-6 py-2 text-center text-xs text-slate-400 flex items-center justify-center gap-2">
          <AlertCircle className="w-3.5 h-3.5 text-amber-400 shrink-0" />
          <span>
            No <span className="font-mono text-slate-300">GEMINI_API_KEY</span> found on backend.
          </span>
          <button
            type="button"
            onClick={() => setSettingsOpen(true)}
            className="text-white underline underline-offset-2 font-medium hover:text-slate-200"
          >
            Configure API key or Simulation Mode
          </button>
        </div>
      )}

      {/* Quiet Error Banner */}
      {globalError && (
        <div className="bg-rose-500/10 border-b border-rose-500/20 px-6 py-2 text-center text-xs text-rose-200 flex items-center justify-center gap-2">
          <AlertCircle className="w-3.5 h-3.5 text-rose-400 shrink-0" />
          <span>{globalError}</span>
          <button
            type="button"
            onClick={() => setGlobalError(null)}
            className="underline ml-2 hover:text-white"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* Spacious Centered Workspace */}
      <main className="max-w-6xl mx-auto w-full px-6 py-8 flex-1 space-y-6">
        {/* Compact Preset Pills */}
        <AnimatePresence initial={false}>
          {showPresets && (
            <motion.div
              initial={{ opacity: 0, y: -4 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -4 }}
              transition={{ duration: 0.18, ease: EASE }}
            >
              <PresetBar
                activePresetId={activePresetId}
                onSelectPreset={handleSelectPreset}
                customPresets={customPresets}
                onSaveCustomPreset={handleSaveCustomPreset}
                onDeleteCustomPreset={handleDeleteCustomPreset}
              />
            </motion.div>
          )}
        </AnimatePresence>

        {/* Focused Claude/ChatGPT-style Prompt Box */}
        <section className="bg-[#13161D] border border-white/[0.06] rounded-[20px] p-6 focus-within:border-white/[0.14] transition-colors">
          <textarea
            rows={4}
            value={sharedPrompt}
            onChange={(e) => setSharedPrompt(e.target.value)}
            placeholder="Enter a prompt, customer scenario, or code snippet to compare side by side…"
            className="w-full bg-transparent text-[15px] text-[#E6E8EC] placeholder:text-slate-500 leading-[1.65] focus:outline-none resize-y"
          />

          <div className="mt-4 pt-3 border-t border-white/[0.05] flex items-center justify-between gap-3">
            <span
              className={`text-xs font-mono tabular-nums ${
                sharedPrompt.length > MAX_PROMPT_CHARS
                  ? 'text-rose-400 font-semibold'
                  : sharedPrompt.length > MAX_PROMPT_CHARS * 0.85
                  ? 'text-amber-400'
                  : 'text-slate-500'
              }`}
            >
              Shared context • {sharedPrompt.length.toLocaleString()} / {MAX_PROMPT_CHARS.toLocaleString()} chars
            </span>

            {isStreaming ? (
              <button
                type="button"
                onClick={handleStopStream}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-rose-500/20 hover:bg-rose-500/30 text-rose-200 border border-rose-500/30 text-xs font-semibold transition"
              >
                <Square className="w-3.5 h-3.5 fill-current" />
                <span>Stop</span>
              </button>
            ) : (
              <button
                type="button"
                onClick={handleStartStream}
                className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-white hover:bg-slate-200 text-[#0B0D11] text-xs font-semibold transition active:scale-[0.98]"
              >
                <Play className="w-3.5 h-3.5 fill-current" />
                <span>Run Comparison</span>
              </button>
            )}
          </div>
        </section>

        {/* Sleek Segmented Controls Right Above Output Cards */}
        <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
          {/* Word Diff & Blind Mode Segmented Toggle */}
          <div className="inline-flex items-center bg-[#13161D] border border-white/[0.06] p-1 rounded-full gap-1">
            <button
              type="button"
              onClick={() => setDiffMode(false)}
              className={`px-3.5 py-1.5 rounded-full text-xs font-medium transition ${
                !diffMode
                  ? 'bg-[#1D222D] text-white'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              Side-by-Side
            </button>
            <button
              type="button"
              onClick={() => setDiffMode(!diffMode)}
              className={`px-3.5 py-1.5 rounded-full text-xs font-medium transition ${
                diffMode
                  ? 'bg-[#1D222D] text-white'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              Word Diff
            </button>
            <div className="w-px h-4 bg-white/[0.08] mx-0.5" />
            <button
              type="button"
              onClick={() => setBlindMode(!blindMode)}
              className={`px-3.5 py-1.5 rounded-full text-xs font-medium transition ${
                blindMode
                  ? 'bg-[#1D222D] text-white'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              {blindMode ? 'Blind Mode: On' : 'Blind Mode'}
            </button>
          </div>

          {/* Vote & Evaluate Controls (visible once outputs exist) */}
          {(outputA || outputB) && (
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => handleVote('A')}
                className={`px-3 py-1.5 rounded-full text-xs font-medium border transition ${
                  userVote === 'A'
                    ? 'bg-white text-[#0B0D11] border-white'
                    : 'bg-[#13161D] text-slate-300 hover:text-white border-white/[0.06]'
                }`}
              >
                {blindMode ? 'Prefer Left' : 'Prefer A'}
              </button>
              <button
                type="button"
                onClick={() => handleVote('B')}
                className={`px-3 py-1.5 rounded-full text-xs font-medium border transition ${
                  userVote === 'B'
                    ? 'bg-white text-[#0B0D11] border-white'
                    : 'bg-[#13161D] text-slate-300 hover:text-white border-white/[0.06]'
                }`}
              >
                {blindMode ? 'Prefer Right' : 'Prefer B'}
              </button>
              <button
                type="button"
                onClick={() => executeEvaluation(outputA, outputB)}
                disabled={evaluating || isStreaming}
                className="px-4 py-1.5 rounded-full text-xs font-semibold bg-[#1D222D] hover:bg-[#252C3A] text-white border border-white/[0.1] transition disabled:opacity-50"
              >
                {evaluating ? 'Scoring…' : 'Evaluate & Score'}
              </button>
            </div>
          )}
        </div>

        {/* Unified Calm Variant A & Variant B Cards */}
        <section className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <VariantCard
            variantKey="A"
            config={configA}
            onChange={setConfigA}
            sharedPrompt={sharedPrompt}
            output={outputA}
            stats={statsA}
            isStreaming={isStreaming}
            error={errorA}
            otherOutput={outputB}
            diffMode={diffMode}
            blindMode={blindMode}
            hasVoted={Boolean(userVote)}
          />
          <VariantCard
            variantKey="B"
            config={configB}
            onChange={setConfigB}
            sharedPrompt={sharedPrompt}
            output={outputB}
            stats={statsB}
            isStreaming={isStreaming}
            error={errorB}
            otherOutput={outputA}
            diffMode={diffMode}
            blindMode={blindMode}
            hasVoted={Boolean(userVote)}
          />
        </section>

        {/* Clean Judge Summary Card */}
        <JudgeScorecard
          scorecard={scorecard}
          loading={evaluating}
          onReEvaluate={() => executeEvaluation(outputA, outputB)}
          configA={configA}
          configB={configB}
        />
      </main>

      {/* Drawers */}
      <HistoryDrawer
        isOpen={historyOpen}
        onClose={() => setHistoryOpen(false)}
        history={history}
        onLoadRun={handleLoadRun}
        onClearHistory={() => setHistory([])}
      />

      <BatchRunner
        isOpen={batchOpen}
        onClose={() => setBatchOpen(false)}
        configA={configA}
        configB={configB}
        apiKey={apiKey}
        mockMode={mockMode}
        onExecuteStream={executeBatchStream}
        onExecuteEvaluate={executeBatchEvaluate}
      />

      {/* API Key & Simulation Modal */}
      <AnimatePresence>
        {settingsOpen && (
          <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.18, ease: EASE }}
              onClick={() => setSettingsOpen(false)}
              className="fixed inset-0 bg-black/70 backdrop-blur-sm"
            />
            <motion.div
              initial={{ opacity: 0, scale: 0.97, y: 6 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.97, y: 6 }}
              transition={{ duration: 0.2, ease: EASE }}
              className="relative w-full max-w-md bg-[#13161D] border border-white/[0.08] rounded-[20px] p-6 z-10 space-y-4 shadow-2xl"
            >
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Key className="w-4 h-4 text-slate-300" />
                  <h3 className="text-sm font-semibold text-white">API Key &amp; Mode</h3>
                </div>
                <button
                  type="button"
                  onClick={() => setSettingsOpen(false)}
                  className="p-1.5 text-slate-400 hover:text-white rounded-lg transition"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>

              <div>
                <label className="text-xs font-medium text-slate-400 block mb-1.5">
                  Bring Your Own Gemini API Key
                </label>
                <input
                  type="password"
                  value={apiKey}
                  onChange={(e) => setApiKey(e.target.value)}
                  placeholder="AIzaSy..."
                  className="w-full bg-[#0B0D11] border border-white/[0.08] rounded-xl px-3.5 py-2.5 text-xs font-mono text-slate-200 focus:outline-none focus:border-white/[0.2]"
                />
                <p className="text-[11px] text-slate-500 mt-1.5">
                  Stored in <span className="font-mono text-slate-400">sessionStorage</span> only for this tab and sent via <span className="font-mono text-slate-400">X-Gemini-Api-Key</span>. Never saved permanently or logged.
                </p>
              </div>

              <label className="flex items-center gap-2.5 cursor-pointer pt-1">
                <input
                  type="checkbox"
                  checked={mockMode}
                  onChange={(e) => setMockMode(e.target.checked)}
                  className="rounded bg-[#0B0D11] border-white/[0.15] text-white focus:ring-0"
                />
                <span className="text-xs text-slate-300">
                  Enable Offline Simulation Mode
                </span>
              </label>

              <div className="pt-2 flex items-center justify-between gap-2">
                <button
                  type="button"
                  onClick={handleClearApiKey}
                  className="px-3.5 py-2 text-xs font-medium text-rose-300 hover:text-rose-200 bg-rose-500/10 hover:bg-rose-500/15 border border-rose-500/20 rounded-xl transition"
                >
                  Clear
                </button>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setSettingsOpen(false)}
                    className="px-4 py-2 text-xs font-medium text-slate-400 hover:text-white transition"
                  >
                    Cancel
                  </button>
                  <button
                    type="button"
                    onClick={() => handleSaveApiKey(apiKey)}
                    className="px-4 py-2 bg-white hover:bg-slate-200 text-[#0B0D11] text-xs font-semibold rounded-xl transition"
                  >
                    Save
                  </button>
                </div>
              </div>
            </motion.div>
          </div>
        )}
      </AnimatePresence>

      {/* Quiet Minimal Footer */}
      <footer className="py-5 px-6 text-center text-xs text-slate-600 flex items-center justify-center gap-3">
        <span>AI Prompt &amp; Style Mixer Arena</span>
        <span>•</span>
        <button
          type="button"
          onClick={() => setSettingsOpen(true)}
          className="hover:text-slate-400 transition"
        >
          API Key &amp; Simulation Settings
        </button>
      </footer>
    </div>
  );
}
