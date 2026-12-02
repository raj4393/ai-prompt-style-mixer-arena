import React, { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Plus, X } from 'lucide-react';
import { WORKFLOW_PRESETS } from './presets';

const EASE = [0.16, 1, 0.3, 1];

export default function PresetBar({
  activePresetId,
  onSelectPreset,
  customPresets,
  onSaveCustomPreset,
  onDeleteCustomPreset,
}) {
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [customTitle, setCustomTitle] = useState('');
  const [customDescription, setCustomDescription] = useState('');

  const allPresets = [...WORKFLOW_PRESETS, ...customPresets];

  const handleSaveModal = (e) => {
    e.preventDefault();
    if (!customTitle.trim()) return;
    onSaveCustomPreset(customTitle.trim(), customDescription.trim());
    setCustomTitle('');
    setCustomDescription('');
    setIsModalOpen(false);
  };

  return (
    <>
      {/* Sleek Single-Line Preset Pills */}
      <div className="flex flex-wrap items-center gap-2">
        {allPresets.map((preset) => {
          const isActive = activePresetId === preset.id;
          const label = preset.shortTitle || preset.title;

          return (
            <div key={preset.id} className="relative inline-flex items-center group">
              <button
                type="button"
                onClick={() => onSelectPreset(preset)}
                className={`relative inline-flex items-center gap-2 px-3.5 py-2 rounded-full text-xs font-medium transition-all duration-150 border ${
                  isActive
                    ? 'bg-[#1D222D] text-white border-white/[0.16] shadow-sm'
                    : 'bg-[#13161D] text-slate-400 hover:text-slate-200 hover:bg-[#181C25] border-white/[0.06]'
                }`}
              >
                <span className="text-sm leading-none">{preset.icon || '⚡'}</span>
                <span>{label}</span>
              </button>

              {preset.isCustom && (
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    onDeleteCustomPreset(preset.id);
                  }}
                  className="ml-1 p-1 rounded-full text-slate-500 hover:text-rose-400 hover:bg-white/[0.05] transition"
                  title="Delete custom preset"
                >
                  <X className="w-3 h-3" />
                </button>
              )}
            </div>
          );
        })}

        <button
          type="button"
          onClick={() => setIsModalOpen(true)}
          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-full text-xs font-medium text-slate-400 hover:text-white bg-transparent hover:bg-[#13161D] border border-dashed border-white/[0.1] hover:border-white/[0.18] transition"
        >
          <Plus className="w-3.5 h-3.5" />
          <span>Save</span>
        </button>
      </div>

      {/* Clean Save Preset Modal */}
      <AnimatePresence>
        {isModalOpen && (
          <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.18, ease: EASE }}
              onClick={() => setIsModalOpen(false)}
              className="fixed inset-0 bg-black/70 backdrop-blur-sm"
            />

            <motion.div
              initial={{ opacity: 0, scale: 0.97, y: 6 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.97, y: 6 }}
              transition={{ duration: 0.2, ease: EASE }}
              className="relative w-full max-w-md bg-[#13161D] border border-white/[0.08] rounded-[20px] p-6 shadow-2xl z-10 space-y-4"
            >
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold text-white">Save Preset</h3>
                <button
                  type="button"
                  onClick={() => setIsModalOpen(false)}
                  className="p-1.5 text-slate-400 hover:text-white rounded-lg transition"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>

              <form onSubmit={handleSaveModal} className="space-y-4">
                <div>
                  <label className="text-xs font-medium text-slate-400 block mb-1.5">
                    Preset Name
                  </label>
                  <input
                    type="text"
                    required
                    value={customTitle}
                    onChange={(e) => setCustomTitle(e.target.value)}
                    placeholder="e.g., Enterprise SQL Audit"
                    className="w-full bg-[#0B0D11] border border-white/[0.08] rounded-xl px-3.5 py-2.5 text-sm text-slate-100 placeholder:text-slate-600 focus:outline-none focus:border-white/[0.2]"
                  />
                </div>

                <div>
                  <label className="text-xs font-medium text-slate-400 block mb-1.5">
                    Notes (optional)
                  </label>
                  <textarea
                    rows={2}
                    value={customDescription}
                    onChange={(e) => setCustomDescription(e.target.value)}
                    placeholder="Short description of this prompt comparison..."
                    className="w-full bg-[#0B0D11] border border-white/[0.08] rounded-xl p-3 text-sm text-slate-100 placeholder:text-slate-600 focus:outline-none focus:border-white/[0.2] resize-none"
                  />
                </div>

                <div className="flex justify-end gap-2 pt-1">
                  <button
                    type="button"
                    onClick={() => setIsModalOpen(false)}
                    className="px-4 py-2 text-xs font-medium text-slate-400 hover:text-white rounded-xl transition"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    className="px-4 py-2 text-xs font-semibold text-[#0B0D11] bg-white hover:bg-slate-200 rounded-xl transition"
                  >
                    Save Preset
                  </button>
                </div>
              </form>
            </motion.div>
          </div>
        )}
      </AnimatePresence>
    </>
  );
}
