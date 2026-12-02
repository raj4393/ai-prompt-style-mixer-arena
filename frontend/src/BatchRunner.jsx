import React, { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Play,
  Layers,
  Download,
  X,
  RotateCw,
} from 'lucide-react';
import { WORKFLOW_PRESETS } from './presets';

const EASE = [0.16, 1, 0.3, 1];

export default function BatchRunner({
  isOpen,
  onClose,
  configA,
  configB,
  apiKey,
  mockMode,
  onExecuteStream,
  onExecuteEvaluate,
}) {
  const [testCases] = useState(
    WORKFLOW_PRESETS.map((p) => ({
      id: p.id,
      title: p.title,
      prompt: p.sharedPrompt,
    }))
  );
  const [isRunning, setIsRunning] = useState(false);
  const [activeIdx, setActiveIdx] = useState(0);
  const [results, setResults] = useState([]);

  const handleStartBatch = async () => {
    setIsRunning(true);
    setResults([]);
    setActiveIdx(0);

    const completedResults = [];

    for (let i = 0; i < testCases.length; i++) {
      setActiveIdx(i);
      const testCase = testCases[i];

      try {
        const streamData = await onExecuteStream(testCase.prompt, configA, configB, apiKey, mockMode);
        const scorecard = await onExecuteEvaluate(
          testCase.prompt,
          streamData.outputA,
          streamData.outputB,
          configA,
          configB,
          apiKey
        );

        const runRecord = {
          caseId: testCase.id,
          title: testCase.title,
          prompt: testCase.prompt,
          outputA: streamData.outputA,
          outputB: streamData.outputB,
          statsA: streamData.statsA,
          statsB: streamData.statsB,
          scorecard,
          winner: scorecard?.constraint_adherence_winner || 'Tie',
        };

        completedResults.push(runRecord);
        setResults([...completedResults]);
      } catch (err) {
        completedResults.push({
          caseId: testCase.id,
          title: testCase.title,
          error: err.message || 'Execution failed',
          winner: 'Error',
        });
        setResults([...completedResults]);
      }
    }

    setIsRunning(false);
  };

  const handleExportBatchJSON = () => {
    const dataStr = 'data:text/json;charset=utf-8,' + encodeURIComponent(JSON.stringify(results, null, 2));
    const dlAnchor = document.createElement('a');
    dlAnchor.setAttribute('href', dataStr);
    dlAnchor.setAttribute('download', `arena_batch_results_${Date.now()}.json`);
    document.body.appendChild(dlAnchor);
    dlAnchor.click();
    dlAnchor.remove();
  };

  const validResults = results.filter((r) => !r.error);
  const totalCompleted = validResults.length;
  const winsA = validResults.filter((r) => r.winner === 'A').length;
  const winsB = validResults.filter((r) => r.winner === 'B').length;
  const winRateA = totalCompleted > 0 ? Math.round((winsA / totalCompleted) * 100) : 0;
  const winRateB = totalCompleted > 0 ? Math.round((winsB / totalCompleted) * 100) : 0;

  const avgLatencyAll =
    totalCompleted > 0
      ? (
          validResults.reduce(
            (acc, r) => acc + ((r.statsA?.latency_ms || 0) + (r.statsB?.latency_ms || 0)) / 2,
            0
          ) /
          totalCompleted /
          1000
        ).toFixed(1)
      : '0.0';

  const totalEstCost1k = validResults
    .reduce((acc, r) => acc + (r.statsA?.est_cost_1k || 0) + (r.statsB?.est_cost_1k || 0), 0)
    .toFixed(2);

  return (
    <AnimatePresence>
      {isOpen && (
        <div className="fixed inset-0 z-50 flex justify-end">
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.2, ease: EASE }}
            onClick={onClose}
            className="fixed inset-0 bg-black/65 backdrop-blur-sm"
          />

          <motion.div
            initial={{ x: '100%' }}
            animate={{ x: 0 }}
            exit={{ x: '100%' }}
            transition={{ duration: 0.25, ease: EASE }}
            className="relative w-full max-w-xl bg-[#13161D] border-l border-white/[0.06] h-full flex flex-col z-10 shadow-2xl"
          >
            {/* Header */}
            <div className="px-6 py-5 border-b border-white/[0.06] flex items-center justify-between">
              <div className="flex items-center gap-3">
                <Layers className="w-4 h-4 text-slate-300" />
                <div>
                  <h3 className="text-sm font-semibold text-white">Batch Suite</h3>
                  <p className="text-xs text-slate-400">Run Variant A vs. Variant B across 3 core scenarios</p>
                </div>
              </div>
              <button
                type="button"
                onClick={onClose}
                className="p-1.5 text-slate-400 hover:text-white rounded-lg transition"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {/* Body */}
            <div className="flex-1 overflow-y-auto p-6 space-y-5">
              <div className="space-y-2.5">
                {testCases.map((tc, idx) => {
                  const result = results.find((r) => r.caseId === tc.id);
                  const isCurrent = isRunning && activeIdx === idx;

                  return (
                    <div
                      key={tc.id}
                      className="p-4 rounded-2xl bg-[#0B0D11] border border-white/[0.05] space-y-1.5"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-sm font-medium text-white">{tc.title}</span>
                        <span className="text-xs font-mono text-slate-400">
                          {isCurrent ? (
                            <span className="inline-flex items-center gap-1.5 text-slate-200">
                              <RotateCw className="w-3 h-3 animate-spin" /> Running…
                            </span>
                          ) : result ? (
                            `Winner: ${result.winner}`
                          ) : (
                            'Ready'
                          )}
                        </span>
                      </div>
                      <p className="text-xs text-slate-500 line-clamp-2 leading-relaxed">
                        {tc.prompt.replace(/\n/g, ' ')}
                      </p>
                    </div>
                  );
                })}
              </div>

              {results.length > 0 && (
                <div className="p-4 rounded-2xl bg-[#0B0D11] border border-white/[0.05] space-y-3">
                  <div className="flex items-center justify-between text-xs text-slate-400">
                    <span>Summary</span>
                    <span className="font-mono tabular-nums">
                      {results.length} / {testCases.length} complete
                    </span>
                  </div>

                  <div className="grid grid-cols-3 gap-3 text-center">
                    <div className="p-3 rounded-xl bg-[#13161D] border border-white/[0.05]">
                      <span className="text-[11px] text-slate-500 block">A / B Win Rate</span>
                      <span className="text-sm font-semibold text-white font-mono tabular-nums mt-0.5 block">
                        {winRateA}% / {winRateB}%
                      </span>
                    </div>
                    <div className="p-3 rounded-xl bg-[#13161D] border border-white/[0.05]">
                      <span className="text-[11px] text-slate-500 block">Avg Latency</span>
                      <span className="text-sm font-semibold text-white font-mono tabular-nums mt-0.5 block">
                        {avgLatencyAll}s
                      </span>
                    </div>
                    <div className="p-3 rounded-xl bg-[#13161D] border border-white/[0.05]">
                      <span className="text-[11px] text-slate-500 block">Est. / 1k runs</span>
                      <span className="text-sm font-semibold text-white font-mono tabular-nums mt-0.5 block">
                        ${totalEstCost1k}
                      </span>
                    </div>
                  </div>
                </div>
              )}
            </div>

            {/* Footer */}
            <div className="px-6 py-4 border-t border-white/[0.06] flex items-center justify-between gap-2">
              {results.length > 0 ? (
                <button
                  type="button"
                  onClick={handleExportBatchJSON}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-medium text-slate-300 hover:text-white bg-[#0B0D11] border border-white/[0.06] rounded-xl transition"
                >
                  <Download className="w-3.5 h-3.5" />
                  <span>Export Report (.json)</span>
                </button>
              ) : (
                <div />
              )}

              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={onClose}
                  className="px-4 py-2 text-xs font-medium text-slate-400 hover:text-white transition"
                >
                  Close
                </button>
                <button
                  type="button"
                  onClick={handleStartBatch}
                  disabled={isRunning}
                  className="inline-flex items-center gap-1.5 px-4 py-2 bg-white hover:bg-slate-200 disabled:opacity-50 text-[#0B0D11] text-xs font-semibold rounded-xl transition"
                >
                  <Play className="w-3.5 h-3.5 fill-current" />
                  <span>{isRunning ? 'Running…' : 'Run 3-Case Suite'}</span>
                </button>
              </div>
            </div>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  );
}
