'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { Gamepad2, ArrowRight, Lock, Mail, Sparkles, UserCheck } from 'lucide-react';
import { useAuth } from '@/lib/auth-context';
import { GoogleSignInButton } from '@/components/auth/GoogleSignInButton';

export default function LoginPage() {
  const router = useRouter();
  const { login } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setIsLoading(true);
    try {
      await login(email, password);
      router.push('/dashboard');
    } catch (err: any) {
      setError(err.message || 'Login failed. Please check your credentials.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleQuickLogin = (demoEmail: string) => {
    setEmail(demoEmail);
    setPassword('password123');
  };

  return (
    <div className="min-h-[80vh] flex items-center justify-center px-4 py-12">
      <div className="w-full max-w-md p-8 rounded-3xl bg-card border border-border/80 shadow-2xl flex flex-col gap-6">
        <div className="flex flex-col items-center text-center gap-2">
          <div className="w-12 h-12 rounded-2xl bg-indigo-600 flex items-center justify-center text-white shadow-glow mb-1">
            <Gamepad2 className="w-6 h-6" />
          </div>
          <h1 className="text-2xl font-black text-white tracking-tight">
            Welcome Back to GameMatch
          </h1>
          <p className="text-xs text-zinc-400">
            Log in to view your personalized recommendations and taste profile.
          </p>
        </div>

        {error && (
          <div className="p-3.5 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-400 text-xs font-medium">
            {error}
          </div>
        )}

        {/* Primary Google Authentication */}
        <GoogleSignInButton />

        <div className="relative flex items-center justify-center my-1">
          <div className="border-t border-border/80 w-full" />
          <span className="bg-card px-3 text-[11px] font-semibold text-zinc-500 uppercase tracking-wider shrink-0">
            Or continue with email
          </span>
        </div>

        <form onSubmit={handleSubmit} className="flex flex-col gap-4">
          <div className="flex flex-col gap-1.5">
            <label className="text-xs font-semibold text-zinc-300">Email Address</label>
            <div className="relative flex items-center">
              <Mail className="absolute left-3.5 w-4 h-4 text-zinc-500" />
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@example.com"
                className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-zinc-900/80 border border-border/80 text-white text-xs placeholder:text-zinc-600 focus:outline-none focus:border-indigo-500 transition-colors"
              />
            </div>
          </div>

          <div className="flex flex-col gap-1.5">
            <label className="text-xs font-semibold text-zinc-300">Password</label>
            <div className="relative flex items-center">
              <Lock className="absolute left-3.5 w-4 h-4 text-zinc-500" />
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-zinc-900/80 border border-border/80 text-white text-xs placeholder:text-zinc-600 focus:outline-none focus:border-indigo-500 transition-colors"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={isLoading}
            className="mt-2 w-full py-3 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-bold shadow-glow transition-all disabled:opacity-50 flex items-center justify-center gap-2"
          >
            {isLoading ? 'Signing In...' : 'Sign In'}
            <ArrowRight className="w-4 h-4" />
          </button>
        </form>

        {/* Quick Persona Switcher for Instant Testing */}
        <div className="p-4 rounded-2xl bg-zinc-900/60 border border-border/60 flex flex-col gap-2.5">
          <div className="flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-indigo-400">
            <UserCheck className="w-3.5 h-3.5" />
            <span>One-Click Test Personas (Pre-Seeded)</span>
          </div>

          <div className="grid grid-cols-1 gap-1.5 text-xs">
            <button
              type="button"
              onClick={() => handleQuickLogin('storylover@gamematch.ai')}
              className="px-3 py-2 rounded-lg bg-zinc-800/80 hover:bg-indigo-900/30 border border-transparent hover:border-indigo-500/30 text-zinc-300 text-left transition-all flex items-center justify-between"
            >
              <div>
                <span className="font-semibold text-white">Elena:</span> Story & RPG Lover
              </div>
              <span className="text-[10px] text-indigo-400 font-mono">Fill</span>
            </button>

            <button
              type="button"
              onClick={() => handleQuickLogin('hardcore@gamematch.ai')}
              className="px-3 py-2 rounded-lg bg-zinc-800/80 hover:bg-indigo-900/30 border border-transparent hover:border-indigo-500/30 text-zinc-300 text-left transition-all flex items-center justify-between"
            >
              <div>
                <span className="font-semibold text-white">Marcus:</span> Hardcore Competitor
              </div>
              <span className="text-[10px] text-indigo-400 font-mono">Fill</span>
            </button>

            <button
              type="button"
              onClick={() => handleQuickLogin('cozygamer@gamematch.ai')}
              className="px-3 py-2 rounded-lg bg-zinc-800/80 hover:bg-indigo-900/30 border border-transparent hover:border-indigo-500/30 text-zinc-300 text-left transition-all flex items-center justify-between"
            >
              <div>
                <span className="font-semibold text-white">Chloe:</span> Cozy & Casual
              </div>
              <span className="text-[10px] text-indigo-400 font-mono">Fill</span>
            </button>
          </div>
        </div>

        <div className="text-center text-xs text-zinc-400">
          Don't have an account?{' '}
          <Link href="/auth/signup" className="text-indigo-400 hover:text-indigo-300 font-semibold">
            Create an account
          </Link>
        </div>
      </div>
    </div>
  );
}
