export interface User {
  id: string;
  email: string;
  display_name: string;
  subscription_tier: string;
  is_active: boolean;
  is_admin: boolean;
  steam_id?: string;
  avatar_url?: string;
  last_login_at?: string;
  onboarding_completed: boolean;
  preference_vector?: Record<string, number>;
  positive_taste_vector?: Record<string, number>;
  negative_taste_vector?: Record<string, number>;
  dimension_confidence?: Record<string, number>;
  taste_quiz_answers?: Record<string, any>;
  custom_dimension_weights?: Record<string, number>;
  created_at: string;
  updated_at: string;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user: User;
}

export interface TasteProfileDimension {
  dimension_key: string;
  display_name: string;
  score: number; // 0.0 - 1.0
  weight: number;
  description: string;
  low_label: string;
  high_label: string;
}

export interface TasteProfile {
  user_id: string;
  onboarding_completed: boolean;
  total_ratings_count: number;
  confidence_level: 'Low' | 'Moderate' | 'High' | 'Very High';
  primary_archetype: string;
  archetype_description: string;
  dimensions: TasteProfileDimension[];
  strongest_affinities: string[];
  weakest_affinities: string[];
  multi_layer_profile?: Record<string, Record<string, { strength: string; confidence: number; weight: number }>>;
  positive_preferences?: Record<string, Record<string, { strength: string; confidence: number; weight: number }>>;
  negative_preferences?: Record<string, Record<string, { strength: string; confidence: number; weight: number }>>;
  session_preferences?: Record<string, any>;
  explanation?: {
    summary: string;
    highlights: string[];
    avoidances: string[];
    evidence_count: number;
    sample_reasons: string[];
  };
}

export interface GameMediaItem {
  id: string;
  game_id: string;
  media_type: 'cover' | 'screenshot' | 'artwork' | 'background' | 'trailer' | string;
  url: string;
  thumbnail_url?: string;
  width?: number;
  height?: number;
  provider: string;
  external_id?: string;
  sort_order: number;
  is_primary: boolean;
  created_at: string;
  updated_at: string;
}

export interface GameMediaGallery {
  game_id: string;
  game_title: string;
  cover?: GameMediaItem;
  background?: GameMediaItem;
  screenshots: GameMediaItem[];
  artworks: GameMediaItem[];
  trailers: GameMediaItem[];
  total_items: number;
}

export interface QuizOption {
  id: string;
  label: string;
  description?: string;
  icon?: string;
}

export interface QuizQuestion {
  id: string;
  title: string;
  subtitle: string;
  is_multi_select?: boolean;
  options: QuizOption[];
}


export interface Game {
  id: string;
  external_id?: string;
  title: string;
  slug: string;
  tagline?: string;
  description: string;
  cover_image: string;
  banner_image?: string;
  developer?: string;
  publisher?: string;
  release_date?: string;
  base_price: number;
  currency: string;
  critic_score?: number;
  user_score?: number;
  content_rating: string;
  platforms: string[];
  genres: string[];
  tags: string[];
  feature_vector: Record<string, number>;
  game_metadata: Record<string, any>;
  media_items?: GameMediaItem[];

  // Phase 2 Enriched Metadata
  original_title?: string;
  short_description?: string;
  storyline?: string;
  subgenres?: string[];
  gameplay_modes?: string[];
  player_count?: string;
  game_engine?: string;
  franchises?: string[];
  series?: string[];
  categories?: string[];
  website?: string;
  store_links?: Record<string, string>;
  popularity_score?: number;
  playtime_main_hours?: number;
  playtime_completionist_hours?: number;

  // Quality Completeness Scores
  metadata_completeness?: number;
  media_completeness?: number;
  feature_completeness?: number;
  quality_score?: number;
  enrichment_priority?: number;
  ingestion_status?: string;
  last_enriched_at?: string;

  created_at: string;
  updated_at: string;
}

export interface PaginatedGames {
  items: Game[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface Rating {
  id: string;
  user_id: string;
  game_id: string;
  overall_rating: number; // 1.0 - 5.0
  dimension_ratings?: Record<string, number>;
  review_text?: string;
  playtime_hours?: number;
  created_at: string;
  updated_at: string;
}

export interface RatingWithGame extends Rating {
  game_title: string;
  game_slug: string;
  game_cover_image: string;
}

export interface DimensionContribution {
  dimension: string;
  display_name: string;
  user_preference: number;
  game_feature: number;
  weight: number;
  contribution_score: number;
  is_positive: boolean;
  summary: string;
}

export interface RecommendationItem {
  game_id: string;
  game: Game;
  score: number; // 0 - 100
  confidence: number; // 0.0 - 1.0
  confidence_label: string;
  positive_dimensions: DimensionContribution[];
  negative_dimensions: DimensionContribution[];
  supporting_features: string[];
  business_rule_flags: string[];
  vector_version: string;
  cached_explanation?: AIExplanationPayload;
  recommendation_reason?: string;
  matched_dimensions?: string[];
  similar_to?: string;
  strategy?: string;
  potential_mismatches?: string[];
  counterfactual?: boolean;
  match_breakdown?: {
    strong_matches?: string[];
    potential_mismatches?: string[];
    dimension_highlights?: Record<string, number>;
  };
}

export interface RecommendationList {
  items: RecommendationItem[];
  total: number;
  user_ratings_count: number;
  user_confidence_score: number;
  generated_at: string;
  vector_version: string;
  strategy?: string;
}


export interface AIExplanationPayload {
  summary: string;
  why_match: string[];
  potential_mismatch: string[];
  spoiler_free: boolean;
  model_used?: string;
  cached?: boolean;
}

export interface GameCompareItem {
  game: Game;
  match_score?: number;
  confidence?: number;
  strengths: string[];
  potential_drawbacks: string[];
  dimension_scores: Record<string, number>;
}

export interface CompareResponse {
  games: GameCompareItem[];
  common_genres: string[];
  divergent_dimensions: string[];
  dimension_comparison: Record<string, Record<string, number>>;
  summary: string;
}

export interface CatalogueStats {
  total_games: number;
  discovered: number;
  metadata_complete: number;
  media_complete: number;
  vector_complete: number;
  ready_games: number;
  failed: number;
  pending_enrichment: number;
  needs_enrichment: number;
  games_with_media_pct: number;
  games_with_vector_pct: number;
  health_score: number;
  active_jobs_count: number;
  last_sync_at?: string;
  provider_breakdown: Record<string, number>;
  latest_job?: any;
  recommendation_ctr?: number;
  wishlist_conversion?: number;
  average_match_score?: number;
  dismissal_rate?: number;
  top_strategies?: Record<string, number>;
}

export interface GameEnrichmentStatus {
  id: string;
  title: string;
  ingestion_status: string;
  quality_score: number;
  metadata_completeness: number;
  media_completeness: number;
  feature_completeness: number;
  screenshot_count: number;
  is_ready: boolean;
  last_enriched_at?: string;
}

export interface ChatStructuredGame {
  id: string;
  title: string;
  genres: string[];
  cover_image?: string;
  match_score: number;
  critic_score?: number;
  playtime_main_hours?: number;
  platforms?: string[];
  why_matches?: string[];
  potential_mismatches?: string[];
  constraints_satisfied?: string[];
  trade_offs?: string[];
  reason: string;
}

export interface ChatMessage {
  id: string;
  conversation_id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  structured_games?: ChatStructuredGame[];
  tool_calls?: Array<{ name: string; args: any }>;
  tool_results?: any[];
  created_at: string;
}

export interface ChatConversation {
  id: string;
  user_id: string;
  title: string;
  context_game_id?: string;
  active_game_id?: string;
  spoiler_preference?: 'none' | 'minor' | 'full';
  session_intent?: Record<string, any>;
  created_at: string;
  updated_at: string;
  messages?: ChatMessage[];
}

export interface ChatFeedbackPayload {
  game_id: string;
  feedback_type: 'like' | 'dislike' | 'not_interested' | 'dismiss' | 'wishlist_add';
}


