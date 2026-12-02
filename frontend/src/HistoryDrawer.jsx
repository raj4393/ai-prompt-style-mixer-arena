import React from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  X,
  History,
  Trash2,
  Download,
  ArrowUpRight,
} from 'lucide-react';

const EASE = [0.16, 1, 0.3, 1];

export default function HistoryDrawer({
  isOpen,
  onClose,
  history,
  onLoadRun,
  onClearHistory,
}) {
  const handleExportJSON = () => {
    const dataStr = 'data:text/json;charset=utf-8,' + encodeURIComponent(JSON.stringify(history, null, 2));
    const dlAnchor = document.createElement('a');
    dlAnchor.setAttribute('href', dataStr);
    dlAnchor.setAttribute('download', `arena_benchmark_history_${Date.now()}.json`);
    document.body.appendChild(dlAnchor);
    dlAnchor.click();
    dlAnchor.remove();
  };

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
            className="relative w-full max-w-md bg-[#13161D] border-l border-white/[0.06] h-full flex flex-col z-10 shadow-2xl"
          >
            {/* Header */}
            <div className="px-6 py-5 border-b border-white/[0.06] flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <History className="w-4 h-4 text-slate-300" />
                <div>
                  <h3 className="text-sm font-semibold text-white">History</h3>
                  <p className="text-xs text-slate-400 tabular-nums">{history.length} saved runs</p>
                </div>
              </div>

              <div className="flex items-center gap-1">
                {history.length > 0 && (
                  <>
                    <button
                      type="button"
                      onClick={handleExportJSON}
                      className="p-2 text-slate-400 hover:text-white rounded-lg transition"
                      title="Export History (.json)"
                    >
                      <Download className="w-4 h-4" />
                    </button>
                    <button
                      type="button"
                      onClick={onClearHistory}
                      className="p-2 text-slate-400 hover:text-rose-400 rounded-lg transition"
                      title="Clear History"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </>
                )}
                <button
                  type="button"
                  onClick={onClose}
                  className="p-2 text-slate-400 hover:text-white rounded-lg transition"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
            </div>

            {/* Match List */}
            <div className="flex-1 overflow-y-auto p-5 space-y-3">
              {history.length === 0 ? (
                <div className="h-full flex flex-col items-center justify-center text-center text-slate-500 p-6">
                  <History className="w-8 h-8 text-slate-700 mb-2.5" />
                  <p className="text-sm font-medium text-slate-400">No saved runs yet</p>
                  <p className="text-xs text-slate-600 mt-1 max-w-xs">
                    Completed comparisons appear here automatically so you can revisit or export them anytime.
                  </p>
                </div>
              ) : (
                history.map((run) => {
                  const dateStr = new Date(run.timestamp).toLocaleTimeString([], {
                    hour: '2-digit',
                    minute: '2-digit',
                  });
                  const winner = run.scorecard?.constraint_adherence_winner || run.vote;

                  return (
                    <div
                      key={run.id}
                      className="bg-[#0B0D11] border border-white/[0.05] hover:border-white/[0.12] p-4 rounded-2xl transition space-y-2.5"
                    >
                      <div className="flex items-center justify-between text-xs text-slate-500">
                        <span className="font-mono tabular-nums">{dateStr}</span>
                        {winner && (
                          <span className="text-[11px] font-medium text-slate-300">
                            Winner: {winner}
                          </span>
                        )}
                      </div>

                      <p className="text-xs text-slate-200 line-clamp-2 leading-relaxed">
                        {run.prompt}
                      </p>

                      <div className="text-[11px] text-slate-500 font-mono">
                        {run.configA?.model} vs {run.configB?.model}
                      </div>

                      <button
                        type="button"
                        onClick={() => {
                          onLoadRun(run);
                          onClose();
                        }}
                        className="w-full py-2 px-3 bg-[#13161D] hover:bg-[#1D222D] text-slate-200 text-xs font-medium rounded-xl border border-white/[0.06] transition flex items-center justify-center gap-1.5"
                      >
                        <span>Load Into Arena</span>
                        <ArrowUpRight className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  );
                })
              )}
            </div>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  );
}
