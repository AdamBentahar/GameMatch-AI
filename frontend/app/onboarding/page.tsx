'use client';

import React, { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import {
  Sparkles,
  ArrowRight,
  ArrowLeft,
  CheckCircle2,
  BookOpen,
  Swords,
  Compass,
  Coffee,
  Trophy,
  Users,
  Hourglass,
  Sliders,
  Zap,
  Feather,
  Shield,
  Flame,
  Scroll,
  Eye,
  Play,
  Map,
  GitBranch,
  Hammer,
  TrendingUp,
  Crosshair,
  User,
  Smile,
  Target,
  Sun,
  Moon,
  Skull,
  Clock,
  Calendar,
  Infinity as InfinityIcon,
  Award,
  RefreshCcw,
  Dices,
  Palette,
  Monitor,
  Ghost,
  Pickaxe,
  Check,
  HelpCircle,
} from 'lucide-react';
import { QuizQuestion } from '@/lib/types';
import { api } from '@/lib/api-client';
import { useAuth } from '@/lib/auth-context';

// Icon lookup dictionary
const ICON_MAP: Record<string, React.ReactNode> = {
  BookOpen: <BookOpen className="w-5 h-5 text-indigo-400" />,
  Swords: <Swords className="w-5 h-5 text-rose-400" />,
  Compass: <Compass className="w-5 h-5 text-emerald-400" />,
  Coffee: <Coffee className="w-5 h-5 text-amber-400" />,
  Trophy: <Trophy className="w-5 h-5 text-yellow-400" />,
  Users: <Users className="w-5 h-5 text-cyan-400" />,
  Hourglass: <Hourglass className="w-5 h-5 text-blue-400" />,
  Sliders: <Sliders className="w-5 h-5 text-purple-400" />,
  Zap: <Zap className="w-5 h-5 text-amber-400" />,
  Feather: <Feather className="w-5 h-5 text-teal-400" />,
  Shield: <Shield className="w-5 h-5 text-blue-400" />,
  Flame: <Flame className="w-5 h-5 text-orange-400" />,
  Scroll: <Scroll className="w-5 h-5 text-amber-300" />,
  Eye: <Eye className="w-5 h-5 text-indigo-300" />,
  Play: <Play className="w-5 h-5 text-emerald-400" />,
  Map: <Map className="w-5 h-5 text-emerald-300" />,
  GitBranch: <GitBranch className="w-5 h-5 text-purple-400" />,
  ArrowRight: <ArrowRight className="w-5 h-5 text-zinc-400" />,
  Hammer: <Hammer className="w-5 h-5 text-orange-400" />,
  TrendingUp: <TrendingUp className="w-5 h-5 text-blue-400" />,
  Crosshair: <Crosshair className="w-5 h-5 text-red-400" />,
  User: <User className="w-5 h-5 text-zinc-400" />,
  Smile: <Smile className="w-5 h-5 text-green-400" />,
  Target: <Target className="w-5 h-5 text-red-400" />,
  Sun: <Sun className="w-5 h-5 text-amber-400" />,
  Moon: <Moon className="w-5 h-5 text-indigo-300" />,
  Skull: <Skull className="w-5 h-5 text-rose-500" />,
  Clock: <Clock className="w-5 h-5 text-teal-400" />,
  Calendar: <Calendar className="w-5 h-5 text-blue-400" />,
  Infinity: <InfinityIcon className="w-5 h-5 text-purple-400" />,
  Award: <Award className="w-5 h-5 text-yellow-400" />,
  RefreshCcw: <RefreshCcw className="w-5 h-5 text-cyan-400" />,
  Dices: <Dices className="w-5 h-5 text-pink-400" />,
  Palette: <Palette className="w-5 h-5 text-violet-400" />,
  Monitor: <Monitor className="w-5 h-5 text-sky-400" />,
  Sparkles: <Sparkles className="w-5 h-5 text-amber-300" />,
  Ghost: <Ghost className="w-5 h-5 text-violet-400" />,
  Pickaxe: <Pickaxe className="w-5 h-5 text-orange-400" />,
};

export default function OnboardingPage() {
  const router = useRouter();
  const { refreshUser } = useAuth();
  const [questions, setQuestions] = useState<QuizQuestion[]>([]);
  const [currentStep, setCurrentStep] = useState(0);
  const [answers, setAnswers] = useState<Record<string, any>>({});
  const [isLoading, setIsLoading] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    async function loadQuiz() {
      try {
        const qList = await api.getQuizQuestions();
        setQuestions(qList);
      } catch (err) {
        console.error('Failed to load taste quiz questions', err);
      } finally {
        setIsLoading(false);
      }
    }
    loadQuiz();
  }, []);

  const currentQ = questions[currentStep];
  const totalSteps = questions.length;
  const isLastStep = currentStep === totalSteps - 1;

  const handleSelectOption = (optId: string) => {
    if (!currentQ) return;

    if (currentQ.is_multi_select) {
      const currentSelected: string[] = answers[currentQ.id] || [];
      const updated = currentSelected.includes(optId)
        ? currentSelected.filter((id) => id !== optId)
        : [...currentSelected, optId];
      setAnswers((prev) => ({ ...prev, [currentQ.id]: updated }));
    } else {
      setAnswers((prev) => ({ ...prev, [currentQ.id]: optId }));
      // Automatically advance to next question after small pause
      if (!isLastStep) {
        setTimeout(() => {
          setCurrentStep((prev) => prev + 1);
        }, 220);
      }
    }
  };

  const isCurrentAnswered = () => {
    if (!currentQ) return false;
    const ans = answers[currentQ.id];
    if (currentQ.is_multi_select) {
      return true; // multi-select dealbreakers are optional
    }
    return ans !== undefined && ans !== null && ans !== '';
  };

  const answeredCount = Object.keys(answers).length;
  const progressPct = totalSteps > 0 ? Math.round(((currentStep + 1) / totalSteps) * 100) : 0;

  const handleSubmitQuiz = async () => {
    setIsSubmitting(true);
    try {
      await api.submitQuiz(answers);
      await refreshUser();
      router.push('/recommendations');
    } catch (err) {
      console.error('Failed to submit onboarding quiz', err);
      setIsSubmitting(false);
    }
  };

  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <div className="flex flex-col items-center gap-3">
          <div className="w-8 h-8 border-2 border-indigo-500 border-t-transparent rounded-full animate-spin" />
          <p className="text-xs text-zinc-400">Loading your taste calibration quiz...</p>
        </div>
      </div>
    );
  }

  if (!currentQ) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <p className="text-zinc-400 text-sm">No quiz questions available.</p>
      </div>
    );
  }

  const selectedAnswers = answers[currentQ.id];

  return (
    <div className="min-h-screen max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-12 flex flex-col items-center justify-center">
      {/* Quiz Header Badge */}
      <div className="text-center max-w-2xl mb-8">
        <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-indigo-500/10 border border-indigo-500/30 text-indigo-300 text-xs font-semibold mb-3">
          <Sparkles className="w-3.5 h-3.5 text-indigo-400" />
          <span>Cold-Start Taste Calibration</span>
        </div>
        <h1 className="text-2xl sm:text-3xl font-black text-white tracking-tight">
          Calibrate Your Gaming DNA
        </h1>
        <p className="text-xs sm:text-sm text-zinc-400 mt-2 max-w-xl mx-auto">
          Answer a few quick questions about what you love and dislike in games.
          GameMatch AI maps your answers directly into an 11-dimensional taste vector without requiring 10 ratings.
        </p>

        {/* Progress Tracker Pill */}
        <div className="mt-6 inline-flex items-center gap-3 px-4 py-2 rounded-2xl bg-card border border-border/80 shadow-lg">
          <div className="flex items-center gap-1.5 text-xs font-bold">
            <span className="text-indigo-400">Question {currentStep + 1}</span>
            <span className="text-zinc-500">/</span>
            <span className="text-zinc-400">{totalSteps}</span>
          </div>

          <div className="w-32 h-2 bg-zinc-800 rounded-full overflow-hidden">
            <div
              className="h-full bg-indigo-500 transition-all duration-300 rounded-full"
              style={{ width: `${progressPct}%` }}
            />
          </div>

          <span className="text-[11px] text-zinc-500 font-medium">{progressPct}%</span>
        </div>
      </div>

      {/* Main Question Card */}
      <div className="w-full bg-card/60 backdrop-blur-md border border-border/80 rounded-2xl p-6 sm:p-8 shadow-xl">
        <div className="mb-6">
          <h2 className="text-xl sm:text-2xl font-bold text-white tracking-tight">
            {currentQ.title}
          </h2>
          <p className="text-xs sm:text-sm text-zinc-400 mt-1">
            {currentQ.subtitle}
            {currentQ.is_multi_select && (
              <span className="ml-2 text-indigo-400 font-semibold">(Select all that apply, or skip)</span>
            )}
          </p>
        </div>

        {/* Options Grid */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
          {currentQ.options.map((opt) => {
            const isSelected = currentQ.is_multi_select
              ? Array.isArray(selectedAnswers) && selectedAnswers.includes(opt.id)
              : selectedAnswers === opt.id;

            return (
              <button
                key={opt.id}
                type="button"
                onClick={() => handleSelectOption(opt.id)}
                className={`flex items-start gap-4 p-4 rounded-xl border text-left transition-all duration-200 group ${
                  isSelected
                    ? 'bg-indigo-500/15 border-indigo-500 shadow-sm shadow-indigo-500/20'
                    : 'bg-zinc-900/40 border-border/60 hover:bg-zinc-800/40 hover:border-zinc-700'
                }`}
              >
                <div
                  className={`p-2 rounded-lg shrink-0 transition-colors ${
                    isSelected
                      ? 'bg-indigo-500/20 text-indigo-300'
                      : 'bg-zinc-800/70 text-zinc-400 group-hover:text-zinc-200'
                  }`}
                >
                  {opt.icon && ICON_MAP[opt.icon] ? ICON_MAP[opt.icon] : <HelpCircle className="w-5 h-5 text-indigo-400" />}
                </div>

                <div className="flex-1 min-w-0">
                  <div className="flex items-center justify-between gap-2">
                    <span className={`text-sm font-semibold ${isSelected ? 'text-white' : 'text-zinc-200'}`}>
                      {opt.label}
                    </span>
                    {isSelected && (
                      <CheckCircle2 className="w-4 h-4 text-indigo-400 shrink-0 animate-in zoom-in" />
                    )}
                  </div>
                  {opt.description && (
                    <p className="text-xs text-zinc-400 mt-1 leading-relaxed">
                      {opt.description}
                    </p>
                  )}
                </div>
              </button>
            );
          })}
        </div>

        {/* Step Navigation Controls */}
        <div className="mt-8 pt-6 border-t border-border/60 flex items-center justify-between">
          <button
            type="button"
            disabled={currentStep === 0}
            onClick={() => setCurrentStep((prev) => Math.max(0, prev - 1))}
            className={`inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-semibold transition-colors ${
              currentStep === 0
                ? 'opacity-30 cursor-not-allowed text-zinc-600'
                : 'text-zinc-400 hover:text-white hover:bg-zinc-800/60'
            }`}
          >
            <ArrowLeft className="w-4 h-4" />
            <span>Previous</span>
          </button>

          <div className="flex items-center gap-3">
            {!isLastStep && (
              <button
                type="button"
                onClick={() => setCurrentStep((prev) => Math.min(totalSteps - 1, prev + 1))}
                className="px-3.5 py-2 rounded-xl text-xs font-semibold text-zinc-400 hover:text-white hover:bg-zinc-800/60 transition-colors"
              >
                Skip
              </button>
            )}

            {isLastStep ? (
              <button
                type="button"
                disabled={isSubmitting}
                onClick={handleSubmitQuiz}
                className="inline-flex items-center gap-2 px-6 py-2.5 rounded-xl bg-gradient-to-r from-indigo-500 to-purple-600 hover:from-indigo-600 hover:to-purple-700 text-white font-bold text-xs shadow-lg shadow-indigo-500/25 transition-all transform hover:scale-[1.02] active:scale-[0.98] disabled:opacity-50"
              >
                {isSubmitting ? (
                  <>
                    <div className="w-3.5 h-3.5 border-2 border-white border-t-transparent rounded-full animate-spin" />
                    <span>Calibrating DNA...</span>
                  </>
                ) : (
                  <>
                    <span>Generate Personalized Recommendations</span>
                    <ArrowRight className="w-4 h-4" />
                  </>
                )}
              </button>
            ) : (
              <button
                type="button"
                disabled={!isCurrentAnswered()}
                onClick={() => setCurrentStep((prev) => Math.min(totalSteps - 1, prev + 1))}
                className="inline-flex items-center gap-1.5 px-5 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-bold text-xs transition-all disabled:opacity-30 disabled:cursor-not-allowed"
              >
                <span>Continue</span>
                <ArrowRight className="w-4 h-4" />
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
