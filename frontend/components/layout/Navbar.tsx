'use client';

import React, { useState, useRef, useEffect } from 'react';
import Link from 'next/link';
import Image from 'next/image';
import { usePathname, useRouter } from 'next/navigation';
import {
  Sparkles,
  Compass,
  Search,
  Scale,
  User as UserIcon,
  LogOut,
  Gamepad2,
  Database,
  BotMessageSquare,
  Heart,
  Settings,
  ChevronDown,
  Menu,
  X,
} from 'lucide-react';
import { useAuth } from '@/lib/auth-context';
import { GoogleSignInButton } from '@/components/auth/GoogleSignInButton';

export function Navbar() {
  const pathname = usePathname();
  const router = useRouter();
  const { user, logout } = useAuth();
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [avatarFailed, setAvatarFailed] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);

  // Close dropdown and mobile menu on outside click or route change
  useEffect(() => {
    setDropdownOpen(false);
    setMobileMenuOpen(false);
  }, [pathname]);

  useEffect(() => {
    function handleClickOutside(e: MouseEvent) {
      if (dropdownRef.current && !dropdownRef.current.contains(e.target as Node)) {
        setDropdownOpen(false);
      }
    }
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const navLinks = [
    { href: '/dashboard', label: 'Dashboard', icon: Compass, protected: true },
    { href: '/recommendations', label: 'Discovery', icon: Sparkles, protected: true },
    { href: '/chat', label: 'AI Companion', icon: BotMessageSquare, protected: true, highlight: true },
    { href: '/games/search', label: 'Search', icon: Search },
    { href: '/compare', label: 'Compare', icon: Scale },
    { href: '/profile', label: 'Taste Profile', icon: UserIcon, protected: true },
    { href: '/admin/catalogue', label: 'Catalogue Admin', icon: Database },
  ];

  const handleSignOut = async () => {
    setDropdownOpen(false);
    await logout();
    router.push('/');
  };

  return (
    <nav className="sticky top-0 z-40 w-full border-b border-border/80 bg-background/90 backdrop-blur-md">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
        {/* Brand Logo */}
        <Link href={user ? '/dashboard' : '/'} className="flex items-center gap-2.5 group">
          <div className="w-8 h-8 rounded-xl bg-indigo-600 flex items-center justify-center transition-transform group-hover:scale-105 shadow-sm">
            <Gamepad2 className="w-4 h-4 text-white" />
          </div>
          <div className="flex flex-col">
            <span className="text-base font-black tracking-tight text-white flex items-center gap-1.5">
              GameMatch <span className="text-indigo-400 font-bold text-[10px] px-1.5 py-0.5 rounded bg-indigo-500/15 border border-indigo-500/25">AI</span>
            </span>
          </div>
        </Link>

        {/* Desktop Nav Links */}
        <div className="hidden md:flex items-center gap-1">
          {navLinks.map((link) => {
            if (link.protected && !user) return null;
            const Icon = link.icon;
            const isActive = pathname === link.href;
            return (
              <Link
                key={link.href}
                href={link.href}
                className={`flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-semibold transition-all ${
                  isActive
                    ? 'bg-indigo-600/20 text-indigo-300 border border-indigo-500/30 shadow-sm'
                    : link.highlight
                    ? 'text-cyan-400 hover:text-cyan-300 hover:bg-cyan-500/10 font-bold'
                    : 'text-zinc-400 hover:text-white hover:bg-zinc-800/60'
                }`}
              >
                <Icon className={`w-3.5 h-3.5 ${link.highlight ? 'text-cyan-400' : ''}`} />
                <span>{link.label}</span>
              </Link>
            );
          })}
        </div>

        {/* User Authentication & Mobile Menu Toggle */}
        <div className="flex items-center gap-2 sm:gap-3">
          {user ? (
            <div className="relative" ref={dropdownRef}>
              <button
                type="button"
                onClick={() => setDropdownOpen((prev) => !prev)}
                className="flex items-center gap-2 px-2.5 py-1.5 rounded-xl bg-card border border-border/80 hover:border-indigo-500/40 transition-all hover:bg-zinc-800/80"
              >
                {user.avatar_url && !avatarFailed ? (
                  <div className="relative w-7 h-7 rounded-full overflow-hidden border border-indigo-500/40 shrink-0 bg-zinc-800">
                    <img
                      src={user.avatar_url}
                      alt={user.display_name}
                      referrerPolicy="no-referrer"
                      onError={() => setAvatarFailed(true)}
                      className="w-full h-full object-cover"
                    />
                  </div>
                ) : (
                  <div className="w-7 h-7 rounded-full bg-indigo-600 flex items-center justify-center text-xs font-bold text-white shrink-0">
                    {user.display_name.charAt(0).toUpperCase()}
                  </div>
                )}
                <span className="text-xs font-bold text-zinc-200 max-w-[110px] truncate hidden sm:inline">
                  {user.display_name}
                </span>
                <ChevronDown className={`w-3.5 h-3.5 text-zinc-400 transition-transform ${dropdownOpen ? 'rotate-180' : ''}`} />
              </button>

              {/* Authenticated User Dropdown Menu */}
              {dropdownOpen && (
                <div className="absolute right-0 mt-2 w-56 rounded-2xl bg-card/95 backdrop-blur-2xl border border-border/90 shadow-card p-1.5 z-50 animate-in fade-in zoom-in-95 flex flex-col gap-0.5">
                  <div className="px-3 py-2 border-b border-border/60 mb-1">
                    <p className="text-xs font-bold text-white truncate">{user.display_name}</p>
                    <p className="text-[10px] text-zinc-400 truncate">{user.email}</p>
                  </div>

                  <Link
                    href="/profile"
                    onClick={() => setDropdownOpen(false)}
                    className="flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-medium text-zinc-300 hover:text-white hover:bg-zinc-800/70 transition-colors"
                  >
                    <Compass className="w-3.5 h-3.5 text-indigo-400" />
                    <span>Gaming DNA & Profile</span>
                  </Link>

                  <Link
                    href="/recommendations"
                    onClick={() => setDropdownOpen(false)}
                    className="flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-medium text-zinc-300 hover:text-white hover:bg-zinc-800/70 transition-colors"
                  >
                    <Sparkles className="w-3.5 h-3.5 text-indigo-400" />
                    <span>Recommendations</span>
                  </Link>

                  <Link
                    href="/wishlist"
                    onClick={() => setDropdownOpen(false)}
                    className="flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-medium text-zinc-300 hover:text-white hover:bg-zinc-800/70 transition-colors"
                  >
                    <Heart className="w-3.5 h-3.5 text-rose-400" />
                    <span>Wishlist & Saved</span>
                  </Link>

                  <Link
                    href="/chat"
                    onClick={() => setDropdownOpen(false)}
                    className="flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-bold text-cyan-300 hover:bg-cyan-500/10 transition-colors"
                  >
                    <BotMessageSquare className="w-3.5 h-3.5 text-cyan-400" />
                    <span>AI Companion</span>
                  </Link>

                  <div className="border-t border-border/60 my-1" />

                  <button
                    type="button"
                    onClick={handleSignOut}
                    className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-semibold text-rose-400 hover:bg-rose-500/10 transition-colors text-left"
                  >
                    <LogOut className="w-3.5 h-3.5" />
                    <span>Sign out</span>
                  </button>
                </div>
              )}
            </div>
          ) : (
            <div className="flex items-center gap-2">
              <div className="hidden sm:block">
                <GoogleSignInButton variant="secondary" className="!py-1.5 !px-3 !text-xs" />
              </div>
              <Link
                href="/auth/login"
                className="px-3 py-1.5 rounded-xl text-xs font-semibold text-zinc-300 hover:text-white hover:bg-zinc-800/80 transition-colors"
              >
                Log In
              </Link>
            </div>
          )}

          {/* Mobile Navigation Toggle Button */}
          <button
            type="button"
            onClick={() => setMobileMenuOpen((prev) => !prev)}
            className="md:hidden p-2 rounded-xl bg-card border border-border/80 text-zinc-400 hover:text-white hover:bg-zinc-800 transition-colors"
            aria-label="Toggle navigation menu"
          >
            {mobileMenuOpen ? <X className="w-4 h-4" /> : <Menu className="w-4 h-4" />}
          </button>
        </div>
      </div>

      {/* Mobile Navigation Drawer */}
      {mobileMenuOpen && (
        <div className="md:hidden border-t border-border/80 bg-card/95 backdrop-blur-2xl px-4 py-3 flex flex-col gap-1 animate-in slide-in-from-top-2 duration-200">
          {navLinks.map((link) => {
            if (link.protected && !user) return null;
            const Icon = link.icon;
            const isActive = pathname === link.href;
            return (
              <Link
                key={link.href}
                href={link.href}
                onClick={() => setMobileMenuOpen(false)}
                className={`flex items-center gap-3 px-3 py-2.5 rounded-xl text-xs font-semibold transition-colors ${
                  isActive
                    ? 'bg-indigo-600/20 text-indigo-300 border border-indigo-500/30'
                    : link.highlight
                    ? 'text-cyan-400 hover:bg-cyan-500/10 font-bold'
                    : 'text-zinc-300 hover:text-white hover:bg-zinc-800/70'
                }`}
              >
                <Icon className={`w-4 h-4 ${link.highlight ? 'text-cyan-400' : 'text-zinc-400'}`} />
                <span>{link.label}</span>
              </Link>
            );
          })}
        </div>
      )}
    </nav>
  );
}
