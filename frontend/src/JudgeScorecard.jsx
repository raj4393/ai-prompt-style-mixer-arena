import React, { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  ChevronDown,
  CheckCircle2,
  XCircle,
  RefreshCw,
} from 'lucide-react';

const EASE = [0.16, 1, 0.3, 1];

export default function JudgeScorecard({
  scorecard,
  loading,
  onReEvaluate,
  configA,
  configB,
}) {
  const [showRubric, setShowRubric] = useState(false);

  if (loading) {
    return (
      <div className="w-full bg-[#13161D] border border-white/[0.06] rounded-[20px] p-6 text-center">
        <p className="text-sm text-slate-400">Evaluating responses and checking constraints…</p>
      </div>
    );
  }

  if (!scorecard) return null;

  const winner = scorecard.constraint_adherence_winner;
  const scoreA = scorecard.variant_a_score || 0;
  const scoreB = scorecard.variant_b_score || 0;

  const headline =
    winner === 'A'
      ? `🏆 Variant A Wins • ${scoreA} vs ${scoreB}`
      : winner === 'B'
      ? `🏆 Variant B Wins • ${scoreB} vs ${scoreA}`
      : `🤝 Tie • ${scoreA} vs ${scoreB}`;

  return (
    <motion.section
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.22, ease: EASE }}
      className="w-full bg-[#13161D] border border-white/[0.06] rounded-[20px] p-6 space-y-4"
    >
      {/* Clean Human-Readable Winner Banner */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h3 className="text-base font-semibold text-white tracking-[-0.01em]">
            {headline}
          </h3>
          <p className="text-sm text-slate-300 mt-1.5 leading-[1.65] max-w-3xl">
            {scorecard.reasoning}
          </p>
        </div>

        <button
          type="button"
          onClick={() => setShowRubric(!showRubric)}
          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-medium bg-[#0B0D11] hover:bg-[#181C25] text-slate-300 hover:text-white border border-white/[0.06] transition shrink-0 self-start sm:self-center"
        >
          <span>{showRubric ? 'Hide Detailed Rubric' : 'View Detailed Rubric'}</span>
          <ChevronDown
            className={`w-3.5 h-3.5 transition-transform duration-200 ${
              showRubric ? 'rotate-180' : ''
            }`}
          />
        </button>
      </div>

      {/* Collapsible Detailed Technical Rubric */}
      <AnimatePresence initial={false}>
        {showRubric && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: 'auto' }}
            exit={{ opacity: 0, height: 0 }}
            transition={{ duration: 0.22, ease: EASE }}
            className="overflow-hidden"
          >
            <div className="pt-5 mt-2 border-t border-white/[0.06] space-y-5">
              {/* Deterministic Check Lists */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="bg-[#0B0D11] border border-white/[0.05] rounded-2xl p-4 space-y-2.5">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-semibold text-slate-200">Variant A Checks</span>
                    <span className="text-slate-500 font-mono">{configA?.output_format}</span>
                  </div>
                  <div className="space-y-2">
                    {scorecard.deterministic_checks_a?.map((chk, idx) => (
                      <div key={idx} className="flex items-start gap-2 text-xs">
                        {chk.passed ? (
                          <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 shrink-0 mt-0.5" />
                        ) : (
                          <XCircle className="w-3.5 h-3.5 text-rose-400 shrink-0 mt-0.5" />
                        )}
                        <div className="text-slate-400 leading-relaxed">
                          <span className="text-slate-200 font-medium">{chk.name}:</span> {chk.details}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="bg-[#0B0D11] border border-white/[0.05] rounded-2xl p-4 space-y-2.5">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-semibold text-slate-200">Variant B Checks</span>
                    <span className="text-slate-500 font-mono">{configB?.output_format}</span>
                  </div>
                  <div className="space-y-2">
                    {scorecard.deterministic_checks_b?.map((chk, idx) => (
                      <div key={idx} className="flex items-start gap-2 text-xs">
                        {chk.passed ? (
                          <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 shrink-0 mt-0.5" />
                        ) : (
                          <XCircle className="w-3.5 h-3.5 text-rose-400 shrink-0 mt-0.5" />
                        )}
                        <div className="text-slate-400 leading-relaxed">
                          <span className="text-slate-200 font-medium">{chk.name}:</span> {chk.details}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>

              {/* Recommendation & Key Differentiators */}
              <div className="bg-[#0B0D11] border border-white/[0.05] rounded-2xl p-4 space-y-3">
                <div>
                  <span className="text-[11px] font-medium text-slate-500 uppercase tracking-wider block mb-1">
                    Production Recommendation
                  </span>
                  <p className="text-xs text-slate-200 leading-relaxed">
                    {scorecard.engineering_critique}
                  </p>
                </div>

                {scorecard.key_differentiators && scorecard.key_differentiators.length > 0 && (
                  <ul className="text-xs text-slate-400 space-y-1 list-disc list-inside pt-2 border-t border-white/[0.05]">
                    {scorecard.key_differentiators.map((diff, idx) => (
                      <li key={idx}>{diff}</li>
                    ))}
                  </ul>
                )}

                <div className="flex items-center justify-between pt-2 border-t border-white/[0.05] text-[11px] text-slate-500">
                  <span className="font-mono">Judge: gemini-3.5-flash-lite</span>
                  <button
                    type="button"
                    onClick={onReEvaluate}
                    className="inline-flex items-center gap-1 text-slate-300 hover:text-white transition"
                  >
                    <RefreshCw className="w-3 h-3" />
                    <span>Re-evaluate</span>
                  </button>
                </div>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </motion.section>
  );
}
