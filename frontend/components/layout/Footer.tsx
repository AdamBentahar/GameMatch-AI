'use client';

import React from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { Gamepad2, ShieldCheck, Cpu, Database } from 'lucide-react';

export function Footer() {
  const pathname = usePathname();

  // Do not show footer on full-height interactive chat page
  if (pathname?.startsWith('/chat')) {
    return null;
  }

  return (
    <footer className="w-full border-t border-border/80 bg-card/60 mt-20">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12 flex flex-col md:flex-row items-center justify-between gap-6">
        <div className="flex flex-col items-center md:items-start gap-2">
          <div className="flex items-center gap-2">
            <div className="w-7 h-7 rounded-lg bg-indigo-600 flex items-center justify-center text-white">
              <Gamepad2 className="w-4 h-4" />
            </div>
            <span className="text-sm font-black tracking-tight text-white">
              GameMatch AI
            </span>
          </div>
          <p className="text-xs text-zinc-400 max-w-sm text-center md:text-left">
            Personalized game-discovery powered by a deterministic 11-dimension recommendation engine and isolated AI explanation layer.
          </p>
        </div>

        <div className="flex flex-wrap items-center justify-center gap-6 text-xs text-zinc-400">
          <div className="flex items-center gap-1.5 text-zinc-300">
            <ShieldCheck className="w-4 h-4 text-emerald-400" />
            <span>Deterministic Source of Truth</span>
          </div>
          <div className="flex items-center gap-1.5 text-zinc-300">
            <Cpu className="w-4 h-4 text-indigo-400" />
            <span>11-D Vector Math</span>
          </div>
          <div className="flex items-center gap-1.5 text-zinc-300">
            <Database className="w-4 h-4 text-cyan-400" />
            <span>PostgreSQL & Redis Ready</span>
          </div>
        </div>

        <div className="text-xs text-zinc-500">
          © {new Date().getFullYear()} GameMatch AI. All rights reserved.
        </div>
      </div>
    </footer>
  );
}
