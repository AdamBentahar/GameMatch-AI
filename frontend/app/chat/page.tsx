'use client';

import React, { useState, useEffect, useRef, Suspense } from 'react';
import Link from 'next/link';
import Image from 'next/image';
import { useSearchParams } from 'next/navigation';
import {
  BotMessageSquare,
  Sparkles,
  Send,
  Plus,
  Trash2,
  Edit2,
  Check,
  X,
  ThumbsUp,
  ThumbsDown,
  EyeOff,
  RefreshCw,
  ExternalLink,
  Gamepad2,
  Compass,
  Scale,
  Clock,
  Layers,
  HelpCircle,
  MessageSquare,
  Shield,
  ShieldAlert,
  Eye,
  Copy,
  CheckCheck,
} from 'lucide-react';
import { useAuth } from '@/lib/auth-context';
import { api } from '@/lib/api-client';
import { ChatConversation, ChatMessage, ChatStructuredGame } from '@/lib/types';
import { getGameImageUrl } from '@/lib/media';
import { GoogleSignInButton } from '@/components/auth/GoogleSignInButton';

const SUGGESTED_PROMPTS = [
  'Find me a game like Elden Ring but under 20 hours and without crafting',
  'Does Elden Ring have multiple endings? (No spoilers)',
  'Would I like Lies of P based on my taste profile?',
  'What should I play if I loved Red Dead Redemption 2?',
  "Compare Baldur's Gate 3 and Cyberpunk 2077",
  'Give me something completely different from what I usually play',
];

function FormattedMessage({ content }: { content: string }) {
  const lines = content.split('\n');
  const quoteLines: string[] = [];
  const bodyLines: string[] = [];
  let inQuote = true;

  for (const line of lines) {
    if (inQuote && line.startsWith('> ')) {
      quoteLines.push(line.replace(/^>\s*/, ''));
    } else {
      if (line.trim() !== '' || quoteLines.length > 0) {
        inQuote = false;
        bodyLines.push(line);
      }
    }
  }

  const renderInline = (text: string) => {
    const parts = text.split(/(`[^`]+`|\*\*[^*]+\*\*)/g);
    return parts.map((part, i) => {
      if (part.startsWith('`') && part.endsWith('`')) {
        return (
          <code
            key={i}
            className="px-1.5 py-0.5 mx-0.5 rounded bg-zinc-800/90 text-emerald-300 font-mono text-[10px] sm:text-[11px] border border-zinc-700/60 font-semibold"
          >
            {part.slice(1, -1)}
          </code>
        );
      }
      if (part.startsWith('**') && part.endsWith('**')) {
        return (
          <strong key={i} className="font-bold text-white">
            {part.slice(2, -2)}
          </strong>
        );
      }
      if (part.startsWith('*') && part.endsWith('*')) {
        return (
          <em key={i} className="italic text-zinc-300">
            {part.slice(1, -1)}
          </em>
        );
      }
      return part;
    });
  };

  return (
    <div className="flex flex-col gap-3">
      {quoteLines.length > 0 && (
        <div className="p-3.5 rounded-xl bg-indigo-950/40 border border-indigo-500/30 flex flex-col gap-1.5 text-xs text-zinc-200 shadow-sm">
          {quoteLines.map((ql, idx) => (
            <div key={idx} className="flex items-baseline gap-1.5 flex-wrap">
              {renderInline(ql)}
            </div>
          ))}
        </div>
      )}
      <div className="leading-relaxed space-y-2">
        {bodyLines.map((bl, idx) => {
          if (bl.startsWith('### ')) {
            return (
              <h4 key={idx} className="text-sm font-bold text-white mt-2 pt-2 border-t border-border/40">
                {bl.replace('### ', '')}
              </h4>
            );
          }
          if (bl.startsWith('• ') || bl.startsWith('- ')) {
            return (
              <div key={idx} className="flex items-start gap-2 pl-1">
                <span className="text-indigo-400 font-bold shrink-0 mt-0.5">•</span>
                <div className="flex-1">{renderInline(bl.replace(/^[•-]\s*/, ''))}</div>
              </div>
            );
          }
          if (bl.trim() === '') {
            return <div key={idx} className="h-1" />;
          }
          return <p key={idx}>{renderInline(bl)}</p>;
        })}
      </div>
    </div>
  );
}

function ChatGameCard({
  game,
  onInspect,
  onFeedback,
  feedbackStatus,
}: {
  game: ChatStructuredGame;
  onInspect: (g: ChatStructuredGame) => void;
  onFeedback: (id: string, type: 'like' | 'not_interested') => void;
  feedbackStatus?: string;
}) {
  return (
    <div className="flex flex-col rounded-2xl bg-card border border-border/80 overflow-hidden shadow-sm group hover:border-indigo-500/40 transition-all">
      <Link href={`/games/${game.id}`} className="relative aspect-[16/10] w-full block bg-zinc-900 overflow-hidden">
        {game.cover_image ? (
          <Image
            src={getGameImageUrl(game.cover_image, 'medium') || game.cover_image}
            alt={game.title}
            fill
            sizes="300px"
            className="object-cover group-hover:scale-105 transition-transform duration-300"
          />
        ) : (
          <div className="w-full h-full flex items-center justify-center text-xs text-zinc-500">
            {game.title}
          </div>
        )}
        <div className="absolute top-2 inset-x-2 flex items-center justify-between">
          <span className="px-2 py-0.5 rounded-full bg-black/75 backdrop-blur-md text-[10px] font-bold text-emerald-400 border border-emerald-500/30">
            {game.match_score}% Match
          </span>
          {game.critic_score ? (
            <span className="px-2 py-0.5 rounded-full bg-black/75 backdrop-blur-md text-[10px] font-bold text-amber-300 border border-amber-500/30">
              ★ {game.critic_score}
            </span>
          ) : null}
        </div>
      </Link>

      <div className="p-3.5 flex flex-col gap-2 flex-1 justify-between">
        <div className="flex flex-col gap-1.5">
          <div className="flex items-center justify-between gap-1">
            <Link
              href={`/games/${game.id}`}
              className="text-xs font-bold text-white hover:text-indigo-400 transition-colors line-clamp-1"
            >
              {game.title}
            </Link>
            {game.playtime_main_hours ? (
              <span className="text-[10px] font-medium text-zinc-400 shrink-0">
                ⏱ ~{game.playtime_main_hours}h
              </span>
            ) : null}
          </div>

          {/* Applied Constraints Badges */}
          {game.constraints_satisfied && game.constraints_satisfied.length > 0 && (
            <div className="flex flex-wrap gap-1">
              {game.constraints_satisfied.map((cs, idx) => (
                <span
                  key={idx}
                  className="px-1.5 py-0.5 rounded text-[9px] font-semibold bg-emerald-500/15 text-emerald-300 border border-emerald-500/25 flex items-center gap-1"
                >
                  <Check className="w-2.5 h-2.5" />
                  <span>{cs}</span>
                </span>
              ))}
            </div>
          )}

          {/* Trade-offs & Differences vs Anchor */}
          {game.trade_offs && game.trade_offs.length > 0 && (
            <div className="flex flex-wrap gap-1">
              {game.trade_offs.map((to, idx) => (
                <span
                  key={idx}
                  className="px-1.5 py-0.5 rounded text-[9px] font-medium bg-amber-500/10 text-amber-300 border border-amber-500/20 flex items-center gap-1"
                >
                  <Scale className="w-2.5 h-2.5" />
                  <span>{to}</span>
                </span>
              ))}
            </div>
          )}

          {/* Canonical Platforms */}
          {game.platforms && game.platforms.length > 0 && (
            <div className="flex flex-wrap gap-1">
              {game.platforms.slice(0, 3).map((plat) => (
                <span key={plat} className="px-1.5 py-0.5 rounded text-[9px] bg-zinc-900 text-zinc-400 border border-border/60">
                  {plat}
                </span>
              ))}
            </div>
          )}

          <p className="text-[11px] text-zinc-300 line-clamp-2 mt-0.5 leading-relaxed">
            {game.reason}
          </p>

          {/* Why it matches chips */}
          {game.why_matches && game.why_matches.length > 0 && (
            <div className="flex flex-wrap gap-1 pt-0.5">
              {game.why_matches.slice(0, 2).map((item, idx) => (
                <span
                  key={idx}
                  className="px-1.5 py-0.5 rounded text-[9px] font-semibold bg-emerald-500/10 text-emerald-300 border border-emerald-500/20"
                >
                  +{item}
                </span>
              ))}
            </div>
          )}
        </div>

        {/* Footer actions: Why this match, Details, Feedback */}
        <div className="pt-2 border-t border-border/60 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => onInspect(game)}
              className="text-[10px] font-semibold text-indigo-400 hover:text-indigo-300 flex items-center gap-1 hover:underline"
            >
              <Sparkles className="w-2.5 h-2.5" />
              <span>Why this match?</span>
            </button>
            <Link
              href={`/games/${game.id}`}
              className="text-[10px] font-medium text-zinc-400 hover:text-zinc-200 flex items-center gap-0.5"
            >
              <span>Details</span>
              <ExternalLink className="w-2.5 h-2.5" />
            </Link>
          </div>

          <div className="flex items-center gap-1">
            <button
              type="button"
              title="Like this match"
              onClick={() => onFeedback(game.id, 'like')}
              className={`p-1 rounded text-xs transition-colors ${
                feedbackStatus === 'like'
                  ? 'text-emerald-400 bg-emerald-500/10'
                  : 'text-zinc-500 hover:text-emerald-400'
              }`}
            >
              <ThumbsUp className="w-3 h-3" />
            </button>
            <button
              type="button"
              title="Dislike / Not for me"
              onClick={() => onFeedback(game.id, 'not_interested')}
              className={`p-1 rounded text-xs transition-colors ${
                feedbackStatus === 'not_interested'
                  ? 'text-rose-400 bg-rose-500/10'
                  : 'text-zinc-500 hover:text-rose-400'
              }`}
            >
              <ThumbsDown className="w-3 h-3" />
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

function ChatContent() {
  const searchParams = useSearchParams();
  const contextGameId = searchParams.get('gameId');

  const { user, isLoading: authLoading } = useAuth();
  const [conversations, setConversations] = useState<ChatConversation[]>([]);
  const [currentConvoId, setCurrentConvoId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [inputMessage, setInputMessage] = useState('');
  const [isStreaming, setIsStreaming] = useState(false);
  const [streamedText, setStreamedText] = useState('');
  const [streamedGames, setStreamedGames] = useState<ChatStructuredGame[]>([]);
  const [activeTool, setActiveTool] = useState<string | null>(null);
  const [feedbackGiven, setFeedbackGiven] = useState<Record<string, string>>({});
  const [renamingId, setRenamingId] = useState<string | null>(null);
  const [renameValue, setRenameValue] = useState('');
  const [spoilerMode, setSpoilerMode] = useState<'none' | 'minor' | 'full'>('none');
  const [activeGameContext, setActiveGameContext] = useState<string | null>(null);
  const [copiedMessageId, setCopiedMessageId] = useState<string | null>(null);
  const [inspectingGame, setInspectingGame] = useState<ChatStructuredGame | null>(null);

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  // Auto-scroll to bottom of conversation
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, streamedText, activeTool, streamedGames]);

  // Load conversations list for authenticated user
  const loadConversations = async () => {
    if (!user) return;
    try {
      const list = await api.getConversations();
      setConversations(list);
      if (list.length > 0 && !currentConvoId && !contextGameId) {
        selectConversation(list[0].id);
      }
    } catch (err) {
      console.error('Failed to load conversations', err);
    }
  };

  useEffect(() => {
    if (user) {
      loadConversations();
    }
  }, [user]);

  // Handle contextGameId param (e.g. from "Ask GameMatch AI" on Game Details)
  useEffect(() => {
    if (user && contextGameId && !currentConvoId) {
      handleCreateConversation(contextGameId);
    }
  }, [user, contextGameId]);

  const selectConversation = async (id: string) => {
    setCurrentConvoId(id);
    setStreamedText('');
    setStreamedGames([]);
    setActiveTool(null);
    try {
      const convo = await api.getConversation(id);
      setMessages(convo.messages || []);
      if (convo.spoiler_preference) {
        setSpoilerMode(convo.spoiler_preference as 'none' | 'minor' | 'full');
      }
      setActiveGameContext(convo.active_game_id || convo.context_game_id || null);
    } catch (err) {
      console.error('Failed to load conversation details', err);
    }
  };

  const handleSpoilerChange = async (mode: 'none' | 'minor' | 'full') => {
    setSpoilerMode(mode);
    if (currentConvoId) {
      try {
        await api.updateConversation(currentConvoId, { spoiler_preference: mode });
        setConversations((prev) =>
          prev.map((c) => (c.id === currentConvoId ? { ...c, spoiler_preference: mode } : c))
        );
      } catch (err) {
        console.error('Failed to update spoiler preference', err);
      }
    }
  };

  const handleCreateConversation = async (gameId?: string) => {
    if (!user) return;
    try {
      const newConvo = await api.createConversation('New Game Discovery', gameId);
      setConversations((prev) => [newConvo, ...prev]);
      setCurrentConvoId(newConvo.id);
      setMessages([]);
      setStreamedText('');
      setStreamedGames([]);

      if (gameId) {
        setActiveGameContext(gameId);
        // Send initial contextual prompt
        sendMessage("Tell me about this game and whether I'd like it based on my taste profile.", newConvo.id);
      }
    } catch (err) {
      console.error('Failed to create conversation', err);
    }
  };

  const handleDeleteConversation = async (e: React.MouseEvent, id: string) => {
    e.stopPropagation();
    try {
      await api.deleteConversation(id);
      setConversations((prev) => prev.filter((c) => c.id !== id));
      if (currentConvoId === id) {
        const remaining = conversations.filter((c) => c.id !== id);
        if (remaining.length > 0) {
          selectConversation(remaining[0].id);
        } else {
          setCurrentConvoId(null);
          setMessages([]);
        }
      }
    } catch (err) {
      console.error('Failed to delete conversation', err);
    }
  };

  const handleStartRename = (e: React.MouseEvent, convo: ChatConversation) => {
    e.stopPropagation();
    setRenamingId(convo.id);
    setRenameValue(convo.title);
  };

  const handleSaveRename = async (e: React.MouseEvent, id: string) => {
    e.stopPropagation();
    if (!renameValue.trim()) return;
    try {
      await api.renameConversation(id, renameValue.trim());
      setConversations((prev) =>
        prev.map((c) => (c.id === id ? { ...c, title: renameValue.trim() } : c))
      );
      setRenamingId(null);
    } catch (err) {
      console.error('Failed to rename conversation', err);
    }
  };

  const sendMessage = async (textToSend?: string, targetConvoId?: string) => {
    const content = (textToSend || inputMessage).trim();
    if (!content || isStreaming) return;

    let convoId = targetConvoId || currentConvoId;

    // Create conversation on the fly if none selected
    if (!convoId) {
      try {
        const created = await api.createConversation(content.slice(0, 32));
        setConversations((prev) => [created, ...prev]);
        setCurrentConvoId(created.id);
        convoId = created.id;
      } catch {
        return;
      }
    }

    // Add optimistic user message to local state
    const optimisticUserMsg: ChatMessage = {
      id: `temp-${Date.now()}`,
      conversation_id: convoId,
      role: 'user',
      content: content,
      created_at: new Date().toISOString(),
    };

    setMessages((prev) => [...prev, optimisticUserMsg]);
    setInputMessage('');
    setIsStreaming(true);
    setStreamedText('');
    setStreamedGames([]);
    setActiveTool(null);

    try {
      let accumulatedText = '';
      let accumulatedGames: ChatStructuredGame[] = [];

      await api.sendChatMessageStream(
        convoId,
        content,
        {
          onToken: (token) => {
            accumulatedText += token;
            setStreamedText(accumulatedText);
          },
          onToolStart: (tool) => {
            setActiveTool(tool);
          },
          onToolDone: () => {
            setActiveTool(null);
          },
          onGames: (games) => {
            accumulatedGames = games;
            setStreamedGames(games);
          },
          onDone: () => {
            const finalAssistantMsg: ChatMessage = {
              id: `assistant-${Date.now()}`,
              conversation_id: convoId!,
              role: 'assistant',
              content: accumulatedText,
              structured_games: accumulatedGames,
              created_at: new Date().toISOString(),
            };
            setMessages((prev) => [...prev, finalAssistantMsg]);
            setStreamedText('');
            setStreamedGames([]);
            setIsStreaming(false);
            setActiveTool(null);
          },
        },
        {
          activeGameId: activeGameContext || undefined,
        }
      );
    } catch (err) {
      console.error('Streaming error', err);
      setIsStreaming(false);
      setActiveTool(null);
      setMessages((prev) => [
        ...prev,
        {
          id: `err-${Date.now()}`,
          conversation_id: convoId!,
          role: 'assistant',
          content: 'GameMatch AI is temporarily unavailable. You can still explore the catalogue and recommendations.',
          created_at: new Date().toISOString(),
        },
      ]);
    }
  };

  const handleFeedback = async (gameId: string, feedbackType: string) => {
    try {
      setFeedbackGiven((prev) => ({ ...prev, [gameId]: feedbackType }));
      await api.sendChatFeedback(gameId, feedbackType);
    } catch (err) {
      console.error('Failed to submit in-chat feedback', err);
    }
  };

  const handleCopyMessage = async (msgId: string, text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedMessageId(msgId);
      setTimeout(() => setCopiedMessageId(null), 2000);
    } catch {
      // Ignored
    }
  };

  const getToolDisplayName = (tool: string) => {
    switch (tool) {
      case 'get_game_knowledge':
        return 'Consulting verified game knowledge catalog...';
      case 'get_game_statistics':
        return 'Analyzing gameplay completion and mechanics...';
      case 'update_taste_and_session':
        return 'Updating session taste preferences...';
      case 'search_games':
        return 'Searching GameMatch catalogue...';
      case 'get_personalized_recommendations':
        return 'Computing recommendations via taste vector...';
      case 'get_similar_games':
        return 'Calculating multidimensional game similarity...';
      case 'compare_games':
        return 'Comparing games across 11 dimensions...';
      case 'get_user_taste_profile':
        return 'Accessing your calibrated taste affinities...';
      case 'get_game_details':
        return 'Retrieving authentic game specifications...';
      default:
        return 'Consulting GameMatch intelligence...';
    }
  };

  if (authLoading) {
    return (
      <div className="min-h-[70vh] flex flex-col items-center justify-center gap-3">
        <RefreshCw className="w-8 h-8 text-indigo-400 animate-spin" />
        <p className="text-xs text-zinc-400">Connecting to GameMatch AI...</p>
      </div>
    );
  }

  // Unauthenticated Welcome Gate
  if (!user) {
    return (
      <div className="max-w-4xl mx-auto px-4 py-16 flex flex-col items-center text-center gap-8">
        <div className="w-16 h-16 rounded-3xl bg-gradient-to-tr from-indigo-600 to-cyan-500 flex items-center justify-center text-white shadow-glow">
          <BotMessageSquare className="w-9 h-9" />
        </div>
        <div className="max-w-xl flex flex-col gap-3">
          <h1 className="text-3xl sm:text-4xl font-black text-white tracking-tight">
            Meet GameMatch AI
          </h1>
          <p className="text-sm text-zinc-300 leading-relaxed">
            Your personalized game discovery companion. Converse naturally about what you feel like playing, compare game mechanics, refine constraints on the fly, and uncover hidden gems grounded in real data.
          </p>
        </div>

        <div className="w-full max-w-sm p-6 rounded-3xl bg-card border border-border/80 shadow-2xl flex flex-col gap-4">
          <p className="text-xs font-bold text-zinc-300">Sign in to unlock personalized chat</p>
          <GoogleSignInButton variant="primary" />
          <Link
            href="/auth/login"
            className="text-xs font-semibold text-zinc-400 hover:text-white transition-colors"
          >
            Or log in with existing account →
          </Link>
        </div>

        {/* Preview capabilities */}
        <div className="grid sm:grid-cols-3 gap-4 text-left max-w-3xl mt-4">
          <div className="p-4 rounded-2xl bg-card/60 border border-border/60 flex flex-col gap-1.5">
            <Compass className="w-5 h-5 text-indigo-400" />
            <span className="text-xs font-bold text-white">Natural Taste Discovery</span>
            <span className="text-[11px] text-zinc-400">Describe what you want without guessing genre jargon.</span>
          </div>
          <div className="p-4 rounded-2xl bg-card/60 border border-border/60 flex flex-col gap-1.5">
            <Scale className="w-5 h-5 text-cyan-400" />
            <span className="text-xs font-bold text-white">Deep Game Comparisons</span>
            <span className="text-[11px] text-zinc-400">Compare combat, narrative, and length across titles.</span>
          </div>
          <div className="p-4 rounded-2xl bg-card/60 border border-border/60 flex flex-col gap-1.5">
            <Sparkles className="w-5 h-5 text-emerald-400" />
            <span className="text-xs font-bold text-white">Zero Hallucinations</span>
            <span className="text-[11px] text-zinc-400">Directly connected to 108,000+ real game records.</span>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 h-[calc(100vh-5rem)] flex gap-6">
      {/* Left Sidebar: Conversation History */}
      <div className="w-72 shrink-0 hidden md:flex flex-col rounded-3xl bg-card border border-border/80 p-4 gap-4 overflow-hidden">
        <button
          type="button"
          onClick={() => handleCreateConversation()}
          className="w-full py-2.5 px-4 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-bold shadow-glow flex items-center justify-center gap-2 transition-all hover:scale-[1.02]"
        >
          <Plus className="w-4 h-4" />
          <span>New Conversation</span>
        </button>

        <div className="flex items-center justify-between px-1">
          <span className="text-[11px] font-bold uppercase tracking-wider text-zinc-400">
            Recent Conversations
          </span>
          <span className="text-[10px] text-zinc-500 font-mono">{conversations.length}</span>
        </div>

        {/* Conversations List */}
        <div className="flex-1 overflow-y-auto flex flex-col gap-1 pr-1 scrollbar-thin">
          {conversations.length === 0 ? (
            <div className="text-center py-8 text-xs text-zinc-500">
              No saved conversations yet.
            </div>
          ) : (
            conversations.map((c) => {
              const isActive = c.id === currentConvoId;
              const isRenaming = renamingId === c.id;

              return (
                <div
                  key={c.id}
                  onClick={() => !isRenaming && selectConversation(c.id)}
                  className={`group relative flex items-center justify-between px-3 py-2 rounded-xl text-xs cursor-pointer transition-all ${
                    isActive
                      ? 'bg-indigo-600/20 text-indigo-300 border border-indigo-500/30'
                      : 'text-zinc-400 hover:text-white hover:bg-zinc-800/60'
                  }`}
                >
                  <div className="flex items-center gap-2 min-w-0 flex-1 mr-2">
                    <MessageSquare className="w-3.5 h-3.5 shrink-0 text-zinc-500" />
                    {isRenaming ? (
                      <input
                        type="text"
                        value={renameValue}
                        onChange={(e) => setRenameValue(e.target.value)}
                        className="w-full bg-zinc-900 px-1.5 py-0.5 rounded text-xs text-white border border-indigo-500 focus:outline-none"
                        autoFocus
                        onClick={(e) => e.stopPropagation()}
                      />
                    ) : (
                      <span className="truncate font-medium">{c.title}</span>
                    )}
                  </div>

                  {/* Actions: Rename / Delete */}
                  <div className="flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
                    {isRenaming ? (
                      <>
                        <button
                          type="button"
                          onClick={(e) => handleSaveRename(e, c.id)}
                          className="p-1 hover:text-emerald-400"
                        >
                          <Check className="w-3 h-3" />
                        </button>
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            setRenamingId(null);
                          }}
                          className="p-1 hover:text-zinc-400"
                        >
                          <X className="w-3 h-3" />
                        </button>
                      </>
                    ) : (
                      <>
                        <button
                          type="button"
                          onClick={(e) => handleStartRename(e, c)}
                          className="p-1 hover:text-zinc-200"
                          title="Rename"
                        >
                          <Edit2 className="w-3 h-3" />
                        </button>
                        <button
                          type="button"
                          onClick={(e) => handleDeleteConversation(e, c.id)}
                          className="p-1 hover:text-rose-400"
                          title="Delete"
                        >
                          <Trash2 className="w-3 h-3" />
                        </button>
                      </>
                    )}
                  </div>
                </div>
              );
            })
          )}
        </div>
      </div>

      {/* Main Chat Interface */}
      <div className="flex-1 flex flex-col rounded-3xl bg-card border border-border/80 overflow-hidden shadow-2xl">
        {/* Chat Header */}
        <div className="px-6 py-4 border-b border-border/70 flex items-center justify-between bg-zinc-950/40 backdrop-blur-md gap-4 flex-wrap sm:flex-nowrap">
          <div className="flex items-center gap-3 min-w-0">
            <div className="w-8 h-8 rounded-xl bg-indigo-600 flex items-center justify-center text-white shrink-0 shadow-sm">
              <BotMessageSquare className="w-4 h-4" />
            </div>
            <div className="min-w-0">
              <h2 className="text-base font-black text-white tracking-tight flex items-center gap-2 flex-wrap">
                <span>GameMatch AI</span>
                <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-indigo-500/15 text-indigo-300 border border-indigo-500/25">
                  Advisor
                </span>
                {activeGameContext && (
                  <span className="inline-flex items-center gap-1 text-[10px] font-bold px-2 py-0.5 rounded-full bg-indigo-500/20 text-indigo-300 border border-indigo-500/30">
                    <Gamepad2 className="w-3 h-3" />
                    <span>Focus Active</span>
                  </span>
                )}
              </h2>
              <p className="text-xs text-zinc-400 truncate">
                Your personal gaming advisor
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2.5 shrink-0 ml-auto">
            {/* Spoiler Mode Toggle */}
            <div className="flex items-center gap-1 bg-zinc-900/90 border border-border/80 rounded-xl p-1 text-[11px]">
              <span className="text-zinc-400 px-1.5 flex items-center gap-1 font-medium">
                <Shield className="w-3 h-3 text-indigo-400" />
                <span className="hidden md:inline">Spoilers:</span>
              </span>
              <button
                type="button"
                onClick={() => handleSpoilerChange('none')}
                className={`px-2 py-0.5 rounded-lg font-semibold transition-all ${
                  spoilerMode === 'none'
                    ? 'bg-emerald-600/30 text-emerald-300 border border-emerald-500/40'
                    : 'text-zinc-400 hover:text-zinc-200'
                }`}
                title="Strictly spoiler-free summaries"
              >
                None
              </button>
              <button
                type="button"
                onClick={() => handleSpoilerChange('minor')}
                className={`px-2 py-0.5 rounded-lg font-semibold transition-all ${
                  spoilerMode === 'minor'
                    ? 'bg-amber-600/30 text-amber-300 border border-amber-500/40'
                    : 'text-zinc-400 hover:text-zinc-200'
                }`}
                title="High-level structure and thematic context allowed"
              >
                Minor
              </button>
              <button
                type="button"
                onClick={() => handleSpoilerChange('full')}
                className={`px-2 py-0.5 rounded-lg font-semibold transition-all ${
                  spoilerMode === 'full'
                    ? 'bg-rose-600/30 text-rose-300 border border-rose-500/40'
                    : 'text-zinc-400 hover:text-zinc-200'
                }`}
                title="Full plot details and endings allowed"
              >
                Full
              </button>
            </div>

            <div className="hidden lg:flex items-center gap-1.5 px-2.5 py-1 rounded-xl bg-indigo-950/40 border border-indigo-500/30 text-[11px] text-indigo-300 font-medium">
              <Sparkles className="w-3.5 h-3.5 text-indigo-400" />
              <span>Taste Calibrated</span>
            </div>
          </div>
        </div>

        {/* Conversation Stream Area */}
        <div className="flex-1 overflow-y-auto p-6 flex flex-col gap-6 scrollbar-thin">
          {messages.length === 0 && !streamedText && (
            <div className="flex-1 flex flex-col items-center justify-center text-center max-w-xl mx-auto py-8 gap-6">
              <div className="w-14 h-14 rounded-2xl bg-indigo-600/10 border border-indigo-500/30 flex items-center justify-center text-indigo-400 shadow-glow">
                <Sparkles className="w-7 h-7" />
              </div>
              <div className="flex flex-col gap-1.5">
                <h3 className="text-lg font-bold text-white">How can GameMatch help you discover today?</h3>
                <p className="text-xs text-zinc-400">
                  Ask me to find games matching specific gameplay pacing, compare titles, or recommend something outside your comfort zone.
                </p>
              </div>

              {/* Suggested Prompts */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 w-full text-left">
                {SUGGESTED_PROMPTS.map((prompt, idx) => (
                  <button
                    key={idx}
                    type="button"
                    onClick={() => sendMessage(prompt)}
                    className="p-3 rounded-2xl bg-zinc-900/80 border border-border/80 hover:border-indigo-500/40 text-xs text-zinc-300 hover:text-white transition-all text-left flex items-center gap-2 group hover:bg-zinc-800/80"
                  >
                    <span className="text-indigo-400 group-hover:scale-110 transition-transform">→</span>
                    <span>{prompt}</span>
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* Render Saved Messages */}
          {messages.map((m) => {
            const isUser = m.role === 'user';

            return (
              <div
                key={m.id}
                className={`flex gap-3 max-w-3xl ${isUser ? 'ml-auto flex-row-reverse' : 'mr-auto'}`}
              >
                {/* Avatar */}
                <div
                  className={`w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold shrink-0 ${
                    isUser
                      ? 'bg-indigo-600 text-white'
                      : 'bg-indigo-600 text-white shadow-sm'
                  }`}
                >
                  {isUser ? user.display_name.charAt(0).toUpperCase() : <BotMessageSquare className="w-4 h-4" />}
                </div>

                {/* Message Bubble */}
                <div className="flex flex-col gap-2.5 max-w-2xl">
                  <div
                    className={`relative p-4 rounded-2xl text-xs sm:text-sm leading-relaxed shadow-sm group ${
                      isUser
                        ? 'bg-indigo-600 text-white rounded-tr-sm whitespace-pre-line'
                        : 'bg-zinc-900 border border-border/80 text-zinc-200 rounded-tl-sm'
                    }`}
                  >
                    {!isUser && (
                      <button
                        type="button"
                        onClick={() => handleCopyMessage(m.id, m.content)}
                        className="absolute top-3 right-3 p-1.5 rounded-lg text-zinc-500 hover:text-zinc-200 hover:bg-zinc-800/80 transition-colors opacity-0 group-hover:opacity-100"
                        title="Copy response"
                      >
                        {copiedMessageId === m.id ? (
                          <CheckCheck className="w-3.5 h-3.5 text-emerald-400" />
                        ) : (
                          <Copy className="w-3.5 h-3.5" />
                        )}
                      </button>
                    )}
                    {isUser ? m.content : <FormattedMessage content={m.content} />}
                  </div>

                  {/* Render Embedded Recommendation Cards */}
                  {m.structured_games && m.structured_games.length > 0 && (
                    <div className="flex flex-col gap-2 pt-1">
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                        {m.structured_games.map((g) => (
                          <ChatGameCard
                            key={g.id}
                            game={g}
                            onInspect={setInspectingGame}
                            onFeedback={handleFeedback}
                            feedbackStatus={feedbackGiven[g.id]}
                          />
                        ))}
                      </div>

                      {/* Conversational Refinement Quick Chips (Section 17) */}
                      <div className="flex flex-wrap gap-1.5 pt-1">
                        <button
                          type="button"
                          onClick={() => sendMessage('Something shorter')}
                          className="px-2.5 py-1 rounded-lg bg-zinc-900 border border-border/70 hover:border-indigo-500/40 text-[11px] text-zinc-300 hover:text-white transition-colors"
                        >
                          ⏱ Something shorter
                        </button>
                        <button
                          type="button"
                          onClick={() => sendMessage('Something less difficult')}
                          className="px-2.5 py-1 rounded-lg bg-zinc-900 border border-border/70 hover:border-indigo-500/40 text-[11px] text-zinc-300 hover:text-white transition-colors"
                        >
                          🛡 Less difficult
                        </button>
                        <button
                          type="button"
                          onClick={() => sendMessage('Why did you recommend this?')}
                          className="px-2.5 py-1 rounded-lg bg-zinc-900 border border-border/70 hover:border-indigo-500/40 text-[11px] text-zinc-300 hover:text-white transition-colors"
                        >
                          💡 Why this match?
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              </div>
            );
          })}

          {/* Active Tool Execution Indicator */}
          {activeTool && (
            <div className="flex items-center gap-2 px-4 py-2 rounded-2xl bg-indigo-950/40 border border-indigo-500/30 text-indigo-300 text-xs font-semibold w-fit animate-pulse">
              <RefreshCw className="w-3.5 h-3.5 animate-spin text-indigo-400" />
              <span>{getToolDisplayName(activeTool)}</span>
            </div>
          )}

          {/* Active Streamed Assistant Response */}
          {streamedText && (
            <div className="flex gap-3 max-w-3xl mr-auto">
              <div className="w-7 h-7 rounded-full bg-indigo-600 flex items-center justify-center text-white shadow-sm shrink-0">
                <BotMessageSquare className="w-4 h-4" />
              </div>
              <div className="flex flex-col gap-2.5 max-w-2xl">
                <div className="p-4 rounded-2xl rounded-tl-sm bg-zinc-900 border border-border/80 text-zinc-200 text-xs sm:text-sm leading-relaxed shadow-sm">
                  <FormattedMessage content={streamedText} />
                </div>

                {streamedGames.length > 0 && (
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-1">
                    {streamedGames.map((g) => (
                      <ChatGameCard
                        key={g.id}
                        game={g}
                        onInspect={setInspectingGame}
                        onFeedback={handleFeedback}
                        feedbackStatus={feedbackGiven[g.id]}
                      />
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>

        {/* Input Bar Area */}
        <div className="p-4 border-t border-border/70 bg-zinc-950/50 backdrop-blur-md">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              sendMessage();
            }}
            className="flex items-center gap-2 rounded-2xl bg-zinc-900/90 border border-border/80 p-1.5 focus-within:border-indigo-500/50 transition-colors shadow-inner"
          >
            <input
              ref={inputRef}
              type="text"
              value={inputMessage}
              onChange={(e) => setInputMessage(e.target.value)}
              placeholder="Ask anything: endings (spoiler-free), gameplay mechanics, comparisons, or recommendations..."
              disabled={isStreaming}
              className="flex-1 bg-transparent px-4 py-2 text-xs sm:text-sm text-white placeholder:text-zinc-500 focus:outline-none disabled:opacity-50"
            />
            <button
              type="submit"
              disabled={!inputMessage.trim() || isStreaming}
              className="px-4 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 disabled:opacity-30 text-white font-bold text-xs shadow-sm transition-all flex items-center gap-1.5 shrink-0"
            >
              <Send className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">Send</span>
            </button>
          </form>
        </div>
      </div>

      {/* "Why this match?" Breakdown Modal */}
      {inspectingGame && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/75 backdrop-blur-sm animate-in fade-in duration-150">
          <div className="relative w-full max-w-lg rounded-2xl bg-zinc-950 border border-border/90 p-6 shadow-2xl flex flex-col gap-4 max-h-[90vh] overflow-y-auto">
            <button
              type="button"
              onClick={() => setInspectingGame(null)}
              className="absolute top-4 right-4 p-1.5 rounded-lg text-zinc-400 hover:text-white hover:bg-zinc-800 transition-colors"
            >
              <X className="w-4 h-4" />
            </button>

            <div className="flex items-center gap-3">
              <div className="relative w-14 h-14 rounded-xl overflow-hidden bg-zinc-900 shrink-0">
                {inspectingGame.cover_image ? (
                  <Image
                    src={getGameImageUrl(inspectingGame.cover_image, 'thumbnail') || inspectingGame.cover_image}
                    alt={inspectingGame.title}
                    fill
                    className="object-cover"
                  />
                ) : (
                  <div className="w-full h-full flex items-center justify-center text-xs text-zinc-500">
                    {inspectingGame.title}
                  </div>
                )}
              </div>
              <div className="flex flex-col min-w-0">
                <h3 className="text-base font-bold text-white truncate">{inspectingGame.title}</h3>
                <div className="flex items-center gap-2 text-xs text-zinc-400 flex-wrap">
                  <span className="text-emerald-400 font-semibold">{inspectingGame.match_score}% Calibrated Match</span>
                  {inspectingGame.critic_score ? <span>• Metacritic {inspectingGame.critic_score}/100</span> : null}
                  {inspectingGame.playtime_main_hours ? <span>• ~{inspectingGame.playtime_main_hours}h campaign</span> : null}
                </div>
              </div>
            </div>

            {/* Constraints Satisfied */}
            {inspectingGame.constraints_satisfied && inspectingGame.constraints_satisfied.length > 0 && (
              <div className="flex flex-col gap-1.5 p-3 rounded-xl bg-emerald-950/20 border border-emerald-500/30">
                <h4 className="text-xs font-bold text-emerald-300 flex items-center gap-1.5">
                  <Check className="w-3.5 h-3.5" />
                  <span>Hard Constraints Satisfied</span>
                </h4>
                <div className="flex flex-col gap-1">
                  {inspectingGame.constraints_satisfied.map((cs, idx) => (
                    <span key={idx} className="text-xs text-emerald-200 flex items-center gap-1.5">
                      <span className="text-emerald-400 font-bold">✓</span> {cs}
                    </span>
                  ))}
                </div>
              </div>
            )}

            {/* Trade-offs & Contrasts */}
            {inspectingGame.trade_offs && inspectingGame.trade_offs.length > 0 && (
              <div className="flex flex-col gap-1.5 p-3 rounded-xl bg-amber-950/20 border border-amber-500/30">
                <h4 className="text-xs font-bold text-amber-300 flex items-center gap-1.5">
                  <Scale className="w-3.5 h-3.5" />
                  <span>Key Contrasts & Trade-offs</span>
                </h4>
                <div className="flex flex-col gap-1">
                  {inspectingGame.trade_offs.map((to, idx) => (
                    <span key={idx} className="text-xs text-amber-200 flex items-center gap-1.5">
                      <span className="text-amber-400 font-bold">⇄</span> {to}
                    </span>
                  ))}
                </div>
              </div>
            )}

            {/* Dimensional Alignments */}
            {inspectingGame.why_matches && inspectingGame.why_matches.length > 0 && (
              <div className="flex flex-col gap-1.5">
                <h4 className="text-xs font-bold text-zinc-300 flex items-center gap-1.5">
                  <Sparkles className="w-3.5 h-3.5 text-indigo-400" />
                  <span>Gameplay Alignment Factors</span>
                </h4>
                <div className="flex flex-col gap-1 pl-1">
                  {inspectingGame.why_matches.map((wm, idx) => (
                    <span key={idx} className="text-xs text-zinc-300 flex items-center gap-1.5">
                      <span className="text-indigo-400 font-bold">•</span> {wm}
                    </span>
                  ))}
                </div>
              </div>
            )}

            <div className="flex items-center justify-end gap-2 pt-2 border-t border-border/80">
              <button
                type="button"
                onClick={() => setInspectingGame(null)}
                className="px-3 py-1.5 rounded-xl text-xs font-medium text-zinc-400 hover:text-white"
              >
                Close
              </button>
              <Link
                href={`/games/${inspectingGame.id}`}
                className="px-3.5 py-1.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-bold text-xs flex items-center gap-1"
              >
                <span>View Full Game Profile</span>
                <ExternalLink className="w-3 h-3" />
              </Link>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default function ChatPage() {
  return (
    <Suspense
      fallback={
        <div className="min-h-[70vh] flex flex-col items-center justify-center gap-3">
          <RefreshCw className="w-8 h-8 text-indigo-400 animate-spin" />
          <p className="text-xs text-zinc-400">Loading GameMatch AI Companion...</p>
        </div>
      }
    >
      <ChatContent />
    </Suspense>
  );
}
