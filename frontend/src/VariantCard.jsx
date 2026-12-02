import React, { useState, useEffect, useRef } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import * as Diff from 'diff';
import {
  Settings,
  ChevronDown,
  Copy,
  Check,
  AlertCircle,
  EyeOff,
  Code2,
  X,
} from 'lucide-react';
import { MODELS, FORMAT_OPTIONS } from './presets';

const EASE = [0.16, 1, 0.3, 1];

export default function VariantCard({
  variantKey, // 'A' or 'B'
  config,
  onChange,
  sharedPrompt = '',
  output,
  stats,
  isStreaming,
  error,
  otherOutput = '',
  diffMode = false,
  blindMode = false,
  hasVoted = false,
}) {
  const [advancedOpen, setAdvancedOpen] = useState(false);
  const [exportOpen, setExportOpen] = useState(false);
  const [exportTab, setExportTab] = useState('python');
  const [copiedCode, setCopiedCode] = useState(false);
  const [copiedOutput, setCopiedOutput] = useState(false);
  const [copiedPrompt, setCopiedPrompt] = useState(false);
  const contentEndRef = useRef(null);

  const isA = variantKey === 'A';
  const isMasked = blindMode && !hasVoted;

  useEffect(() => {
    if (isStreaming && contentEndRef.current) {
      contentEndRef.current.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }
  }, [output, isStreaming]);

  const compiledPrompt = `[ROLE & PERSONA]\n${config.persona || '(Default AI Assistant)'}\n\n[TONE DIRECTIVE]\n${config.tone || 'Objective & Direct'}\n\n[STRUCTURAL FORMAT]\n${config.output_format}${config.target_word_limit ? `\n\n[LENGTH CONSTRAINT]\nTarget ~${config.target_word_limit} words` : ''}\n\n[PROMPT INSTRUCTIONS]\n${config.prompt || '{{prompt}}'}`;

  const copyTextSafely = async (text) => {
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(text);
        return;
      }
    } catch {
      // Fall back to execCommand below when Clipboard API permission is denied
    }
    try {
      const ta = document.createElement('textarea');
      ta.value = text;
      ta.style.position = 'fixed';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      document.execCommand('copy');
      ta.remove();
    } catch {
      // Ignore if environment disallows copying
    }
  };

  const handleCopyPrompt = () => {
    copyTextSafely(compiledPrompt);
    setCopiedPrompt(true);
    setTimeout(() => setCopiedPrompt(false), 1800);
  };

  const handleCopyOutput = () => {
    if (!output) return;
    copyTextSafely(output);
    setCopiedOutput(true);
    setTimeout(() => setCopiedOutput(false), 1800);
  };

  const renderWordDiff = () => {
    if (!output && !otherOutput) {
      return <p className="text-sm text-slate-500 italic">No response yet.</p>;
    }
    const differences = isA
      ? Diff.diffWords(otherOutput, output)
      : Diff.diffWords(output, otherOutput);

    return (
      <div className="text-sm leading-[1.65] whitespace-pre-wrap select-text text-slate-200">
        {differences.map((part, idx) => {
          if (part.added) {
            return (
              <span
                key={idx}
                className="bg-emerald-500/20 text-emerald-200 rounded px-1 py-0.5"
              >
                {part.value}
              </span>
            );
          }
          if (part.removed) {
            return (
              <span
                key={idx}
                className="bg-rose-500/20 text-rose-200 line-through rounded px-1 py-0.5 opacity-75"
              >
                {part.value}
              </span>
            );
          }
          return <span key={idx}>{part.value}</span>;
        })}
      </div>
    );
  };

  const formatDirectives = {
    'Bullet Points': 'Format the response exclusively using clean, prioritized Markdown bullet points.',
    'Markdown Table': 'Format the response primarily as a well-aligned Markdown table with clear column headers.',
    'Step-by-Step Guide': 'Structure the response as a numbered, sequential Step-by-Step Guide.',
    'Single Paragraph': 'Provide the entire answer as a single, cohesive, self-contained paragraph.',
    'Strict JSON': 'Respond with strictly valid JSON only.',
  };

  const systemParts = [];
  if (config.persona && config.persona.trim()) {
    systemParts.push(`ROLE & PERSONA:\n${config.persona.trim()}`);
  }
  if (config.tone && config.tone.trim()) {
    systemParts.push(`TONE DIRECTIVE:\nMaintain a strictly ${config.tone.trim()} tone throughout.`);
  }
  if (formatDirectives[config.output_format]) {
    systemParts.push(`STRUCTURAL FORMAT:\n${formatDirectives[config.output_format]}`);
  }
  if (config.target_word_limit && Number(config.target_word_limit) > 0) {
    systemParts.push(`LENGTH CONSTRAINT:\nKeep the response strictly around ${config.target_word_limit} words.`);
  }
  const compiledSystemInstruction = systemParts.join('\n\n');

  const vPrompt = (config.prompt || '').trim();
  const sPrompt = (sharedPrompt || '').trim();
  const effectivePrompt =
    sPrompt && vPrompt
      ? vPrompt.includes('{{prompt}}')
        ? vPrompt.replaceAll('{{prompt}}', sPrompt)
        : vPrompt.includes('{{input}}')
        ? vPrompt.replaceAll('{{input}}', sPrompt)
        : `${vPrompt}\n\n[Context/Input]:\n${sPrompt}`
      : vPrompt || sPrompt || 'Provide a comprehensive response.';

  const pythonSnippet = `import os
from google import genai
from google.genai import types

client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))

response = client.models.generate_content(
    model=${JSON.stringify(config.model || 'gemini-3.5-flash-lite')},
    contents=${JSON.stringify(effectivePrompt)},
    config=types.GenerateContentConfig(
        system_instruction=${JSON.stringify(compiledSystemInstruction)},
        temperature=${Number(config.temperature ?? 0.7).toFixed(2)},
    ),
)

print(response.text)`;

  const jsSnippet = `import { GoogleGenAI } from "@google/genai";

const ai = new GoogleGenAI({ apiKey: process.env.GEMINI_API_KEY });

async function main() {
  const response = await ai.models.generateContent({
    model: ${JSON.stringify(config.model || 'gemini-3.5-flash-lite')},
    contents: ${JSON.stringify(effectivePrompt)},
    config: {
      systemInstruction: ${JSON.stringify(compiledSystemInstruction)},
      temperature: ${Number(config.temperature ?? 0.7).toFixed(2)},
    },
  });

  console.log(response.text);
}

main();`;

  const activeCodeSnippet = exportTab === 'python' ? pythonSnippet : jsSnippet;

  const handleCopyCode = () => {
    copyTextSafely(activeCodeSnippet);
    setCopiedCode(true);
    setTimeout(() => setCopiedCode(false), 1800);
  };

  // Minimalist single-line footer telemetry: e.g. "1.8s • 84 tok/s • $0.06/1k"
  const activeModel =
    stats?.pricing_model && stats.pricing_model !== config.model
      ? `${stats.pricing_model} (fallback)`
      : config.model;

  const latencySec = stats?.latency_ms ? `${(stats.latency_ms / 1000).toFixed(1)}s` : null;
  const tokPerSec = stats?.tok_per_sec ? `${Math.round(stats.tok_per_sec)} tok/s` : null;
  const estCost =
    stats?.est_cost_1k !== undefined
      ? `$${
          Number(stats.est_cost_1k) > 0 && Number(stats.est_cost_1k) < 0.01
            ? Number(stats.est_cost_1k).toFixed(3)
            : Number(stats.est_cost_1k).toFixed(2)
        }/1k`
      : null;

  const footerSummary = stats
    ? [latencySec, tokPerSec, estCost].filter(Boolean).join(' • ')
    : `${activeModel} • temp ${Number(config.temperature).toFixed(1)}`;

  const footerTooltip = stats
    ? `Model: ${activeModel} | TTFT: ${stats.ttft_ms} ms | Latency: ${stats.latency_ms} ms | Throughput: ${stats.tok_per_sec} tok/s | Tokens: ${stats.total_tokens} (in ${stats.in_tokens} / out ${stats.out_tokens}) | Est. Cost: $${stats.est_cost_1k} per 1,000 runs`
    : `Configured model: ${config.model}`;

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25, ease: EASE }}
      className="flex flex-col bg-[#13161D] border border-white/[0.06] rounded-[20px] p-6 gap-5 transition-colors"
    >
      {/* Top Section: Clean Title + Role/Style One-Liner + Collapsible Advanced Toggle */}
      <div className="space-y-3.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2.5 min-w-0 flex-1">
            <span
              className={`w-2 h-2 rounded-full shrink-0 ${
                isMasked
                  ? 'bg-slate-400'
                  : isA
                  ? 'bg-sky-400'
                  : 'bg-amber-400'
              } ${isStreaming ? 'animate-pulse' : ''}`}
            />
            {isMasked ? (
              <span className="text-sm font-semibold text-white">
                {isA ? 'Candidate A' : 'Candidate B'}
              </span>
            ) : (
              <input
                type="text"
                value={config.name}
                onChange={(e) => onChange({ ...config, name: e.target.value })}
                aria-label={`Variant ${variantKey} Name`}
                className="flex-1 min-w-0 bg-transparent text-sm font-semibold text-white hover:bg-white/[0.03] px-1.5 py-0.5 -ml-1.5 rounded-lg border border-transparent focus:border-white/[0.1] focus:outline-none transition"
              />
            )}
          </div>

          {!isMasked && (
            <button
              type="button"
              onClick={() => setAdvancedOpen(!advancedOpen)}
              className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-medium border transition ${
                advancedOpen
                  ? 'bg-[#1D222D] text-white border-white/[0.12]'
                  : 'bg-transparent text-slate-400 hover:text-slate-200 border-white/[0.06] hover:bg-white/[0.03]'
              }`}
            >
              <Settings className="w-3.5 h-3.5" />
              <span>Advanced Settings</span>
              <ChevronDown
                className={`w-3.5 h-3.5 transition-transform duration-200 ${
                  advancedOpen ? 'rotate-180' : ''
                }`}
              />
            </button>
          )}
        </div>

        {/* Simple Role / Style One-Line Input (or Masked Note in Blind Mode) */}
        {isMasked ? (
          <div className="flex items-center gap-2 text-xs text-slate-400 bg-[#0B0D11]/60 border border-white/[0.05] rounded-xl px-3.5 py-2.5">
            <EyeOff className="w-3.5 h-3.5 text-slate-500 shrink-0" />
            <span>Role &amp; settings hidden until you cast a preference vote</span>
          </div>
        ) : (
          <div>
            <label className="text-[11px] font-medium text-slate-500 block mb-1">
              Role / Style
            </label>
            <input
              type="text"
              value={config.persona}
              onChange={(e) => onChange({ ...config, persona: e.target.value })}
              placeholder="e.g., Strict Policy Enforcer or Empathetic Helper"
              className="w-full bg-[#0B0D11] border border-white/[0.06] focus:border-white/[0.18] rounded-xl px-3.5 py-2 text-sm text-slate-200 placeholder:text-slate-600 focus:outline-none transition"
            />
          </div>
        )}

        {/* Collapsible Advanced Settings Accordion */}
        <AnimatePresence initial={false}>
          {advancedOpen && !isMasked && (
            <motion.div
              initial={{ opacity: 0, height: 0 }}
              animate={{ opacity: 1, height: 'auto' }}
              exit={{ opacity: 0, height: 0 }}
              transition={{ duration: 0.22, ease: EASE }}
              className="overflow-hidden"
            >
              <div className="pt-3 mt-1 border-t border-white/[0.06] space-y-3.5">
                {/* Target Model & Copy Prompt */}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div>
                    <label className="text-[11px] font-medium text-slate-400 block mb-1">
                      Target Model
                    </label>
                    <select
                      value={config.model}
                      onChange={(e) => onChange({ ...config, model: e.target.value })}
                      className="w-full bg-[#0B0D11] border border-white/[0.06] focus:border-white/[0.18] text-slate-200 text-xs font-mono rounded-xl px-3 py-2 focus:outline-none"
                    >
                      {MODELS.map((m) => (
                        <option key={m.id} value={m.id}>
                          {m.id} ({m.pricing})
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label className="text-[11px] font-medium text-slate-400 block mb-1">
                      Output Format
                    </label>
                    <select
                      value={config.output_format}
                      onChange={(e) => onChange({ ...config, output_format: e.target.value })}
                      className="w-full bg-[#0B0D11] border border-white/[0.06] focus:border-white/[0.18] text-slate-200 text-xs rounded-xl px-3 py-2 focus:outline-none"
                    >
                      {FORMAT_OPTIONS.map((fmt) => (
                        <option key={fmt} value={fmt}>
                          {fmt}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                {/* Tone, Word Limit, Temperature */}
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                  <div>
                    <label className="text-[11px] font-medium text-slate-400 block mb-1">
                      Tone
                    </label>
                    <input
                      type="text"
                      value={config.tone}
                      onChange={(e) => onChange({ ...config, tone: e.target.value })}
                      placeholder="Objective & Direct"
                      className="w-full bg-[#0B0D11] border border-white/[0.06] focus:border-white/[0.18] text-slate-200 text-xs rounded-xl px-3 py-2 focus:outline-none"
                    />
                  </div>

                  <div>
                    <label className="text-[11px] font-medium text-slate-400 block mb-1">
                      Word Limit
                    </label>
                    <input
                      type="number"
                      min="10"
                      max="2000"
                      step="10"
                      value={config.target_word_limit || ''}
                      onChange={(e) =>
                        onChange({
                          ...config,
                          target_word_limit: e.target.value ? parseInt(e.target.value, 10) : null,
                        })
                      }
                      placeholder="Optional"
                      className="w-full bg-[#0B0D11] border border-white/[0.06] focus:border-white/[0.18] text-slate-200 text-xs font-mono tabular-nums rounded-xl px-3 py-2 focus:outline-none"
                    />
                  </div>

                  <div>
                    <div className="flex items-center justify-between mb-1">
                      <label className="text-[11px] font-medium text-slate-400">
                        Temperature
                      </label>
                      <span className="text-[11px] font-mono tabular-nums text-slate-300">
                        {Number(config.temperature).toFixed(2)}
                      </span>
                    </div>
                    <div className="bg-[#0B0D11] border border-white/[0.06] rounded-xl px-3 py-2.5 flex items-center">
                      <input
                        type="range"
                        min="0.0"
                        max="1.5"
                        step="0.05"
                        value={config.temperature}
                        onChange={(e) =>
                          onChange({ ...config, temperature: parseFloat(e.target.value) })
                        }
                        className="w-full calm-slider"
                      />
                    </div>
                  </div>
                </div>

                {/* Variant Instructions + Copy Compiled Prompt */}
                <div>
                  <div className="flex items-center justify-between mb-1">
                    <label className="text-[11px] font-medium text-slate-400">
                      Specific Instructions <span className="font-mono text-slate-600">{'{{prompt}}'}</span>
                    </label>
                    <button
                      type="button"
                      onClick={handleCopyPrompt}
                      className="inline-flex items-center gap-1 text-[11px] text-slate-400 hover:text-white transition"
                    >
                      {copiedPrompt ? (
                        <>
                          <Check className="w-3 h-3 text-emerald-400" />
                          <span className="text-emerald-400">Copied!</span>
                        </>
                      ) : (
                        <>
                          <Copy className="w-3 h-3" />
                          <span>Copy System Prompt</span>
                        </>
                      )}
                    </button>
                  </div>
                  <textarea
                    rows={2}
                    value={config.prompt}
                    onChange={(e) => onChange({ ...config, prompt: e.target.value })}
                    placeholder="Specific instructions for this variant..."
                    className="w-full bg-[#0B0D11] border border-white/[0.06] focus:border-white/[0.18] text-slate-200 text-xs rounded-xl p-2.5 focus:outline-none resize-none"
                  />
                </div>
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      {/* Divider */}
      <div className="border-t border-white/[0.06]" />

      {/* Live Response Area */}
      <div className="flex-1 flex flex-col min-h-[280px]">
        <div className="flex items-center justify-between mb-3">
          <span className="text-xs font-medium text-slate-400">
            {isStreaming ? 'Generating response…' : 'Live Response'}
          </span>
        </div>

        {error && (
          <div className="mb-3 p-3.5 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-200 text-xs flex items-start gap-2.5">
            <AlertCircle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
            <div>
              <p className="font-semibold">Unable to generate response</p>
              <p className="text-rose-200/80 mt-0.5">{error}</p>
            </div>
          </div>
        )}

        <div className="flex-1 overflow-y-auto max-h-[520px] pr-1">
          {diffMode && output && otherOutput ? (
            renderWordDiff()
          ) : output ? (
            <div className="prose prose-invert prose-sm max-w-none prose-calm text-[#E6E8EC] prose-headings:text-white prose-p:text-[#DCE0E8] prose-strong:text-white prose-code:text-slate-200 prose-code:bg-white/[0.06] prose-code:px-1.5 prose-code:py-0.5 prose-code:rounded prose-pre:bg-[#0B0D11] prose-pre:border prose-pre:border-white/[0.06] prose-pre:rounded-xl prose-table:border-collapse prose-th:bg-white/[0.03] prose-th:border prose-th:border-white/[0.07] prose-td:border prose-td:border-white/[0.07] prose-th:px-3 prose-th:py-2 prose-td:px-3 prose-td:py-2">
              <ReactMarkdown remarkPlugins={[remarkGfm]}>
                {output}
              </ReactMarkdown>
              {isStreaming && <span className="calm-cursor" />}
              <div ref={contentEndRef} />
            </div>
          ) : isStreaming ? (
            <div className="flex items-center justify-center h-48 text-sm text-slate-500">
              Thinking…
            </div>
          ) : (
            <div className="flex items-center justify-center h-48 text-sm text-slate-600 rounded-xl bg-[#0B0D11]/50 border border-white/[0.04]">
              Response will appear here once you run a comparison.
            </div>
          )}
        </div>
      </div>

      {/* Minimalist Single-Line Footer Bar */}
      <div
        className="pt-3 border-t border-white/[0.06] flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500 font-mono tabular-nums"
        title={footerTooltip}
      >
        <span>{footerSummary}</span>

        <div className="flex items-center gap-2 font-sans">
          {output && (
            <button
              type="button"
              onClick={handleCopyOutput}
              className="inline-flex items-center gap-1 px-2 py-1 rounded-lg text-[11px] font-medium text-slate-400 hover:text-white hover:bg-white/[0.05] transition"
            >
              {copiedOutput ? (
                <>
                  <Check className="w-3 h-3 text-emerald-400" />
                  <span className="text-emerald-400">Copied</span>
                </>
              ) : (
                <>
                  <Copy className="w-3 h-3" />
                  <span>Copy</span>
                </>
              )}
            </button>
          )}

          <button
            type="button"
            onClick={() => setExportOpen(true)}
            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-[11px] font-medium text-slate-400 hover:text-white bg-[#0B0D11]/70 hover:bg-[#1D222D] border border-white/[0.06] transition"
          >
            <Code2 className="w-3 h-3" />
            <span>&lt;/&gt; Export Code</span>
          </button>
        </div>
      </div>

      {/* Export Code Modal */}
      <AnimatePresence>
        {exportOpen && (
          <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.18, ease: EASE }}
              onClick={() => setExportOpen(false)}
              className="fixed inset-0 bg-black/70 backdrop-blur-sm"
            />
            <motion.div
              initial={{ opacity: 0, scale: 0.97, y: 6 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.97, y: 6 }}
              transition={{ duration: 0.2, ease: EASE }}
              className="relative w-full max-w-2xl bg-[#13161D] border border-white/[0.08] rounded-[20px] p-6 z-10 space-y-4 shadow-2xl"
            >
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="text-sm font-semibold text-white">
                    Export Variant {variantKey} Code
                  </h3>
                  <p className="text-xs text-slate-400 mt-0.5">
                    Ready-to-paste SDK call with your exact model, system instruction, temperature, and prompt
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => setExportOpen(false)}
                  className="p-1.5 text-slate-400 hover:text-white rounded-lg transition"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>

              {/* Language Tabs & Copy Button */}
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="inline-flex items-center bg-[#0B0D11] border border-white/[0.06] p-1 rounded-xl gap-1">
                  <button
                    type="button"
                    onClick={() => setExportTab('python')}
                    className={`px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                      exportTab === 'python'
                        ? 'bg-[#1D222D] text-white'
                        : 'text-slate-400 hover:text-slate-200'
                    }`}
                  >
                    Python (google-genai)
                  </button>
                  <button
                    type="button"
                    onClick={() => setExportTab('javascript')}
                    className={`px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                      exportTab === 'javascript'
                        ? 'bg-[#1D222D] text-white'
                        : 'text-slate-400 hover:text-slate-200'
                    }`}
                  >
                    JavaScript (@google/genai)
                  </button>
                </div>

                <button
                  type="button"
                  onClick={handleCopyCode}
                  className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-white hover:bg-slate-200 text-[#0B0D11] text-xs font-semibold transition"
                >
                  {copiedCode ? (
                    <>
                      <Check className="w-3.5 h-3.5 text-emerald-700" />
                      <span>Copied!</span>
                    </>
                  ) : (
                    <>
                      <Copy className="w-3.5 h-3.5" />
                      <span>Copy Code</span>
                    </>
                  )}
                </button>
              </div>

              <pre className="bg-[#0B0D11] border border-white/[0.06] rounded-xl p-4 text-xs font-mono text-slate-200 overflow-x-auto max-h-[360px] leading-relaxed">
                <code>{activeCodeSnippet}</code>
              </pre>
            </motion.div>
          </div>
        )}
      </AnimatePresence>
    </motion.div>
  );
}
