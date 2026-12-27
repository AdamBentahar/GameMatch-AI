import {
  User,
  TokenResponse,
  Game,
  PaginatedGames,
  Rating,
  RatingWithGame,
  RecommendationList,
  TasteProfile,
  CompareResponse,
  AIExplanationPayload,
  ChatConversation,
  ChatMessage,
} from './types';

const getApiBase = (): string => {
  if (typeof window !== 'undefined') {
    return '/api/v1';
  }
  const rawUrl = process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8000';
  return `${rawUrl.replace(/\/+$/, '')}/api/v1`;
};

class ApiClient {
  private getToken(): string | null {
    if (typeof window === 'undefined') return null;
    return localStorage.getItem('gamematch_token');
  }

  public setTokens(accessToken: string, refreshToken?: string) {
    if (typeof window === 'undefined') return;
    localStorage.setItem('gamematch_token', accessToken);
    if (refreshToken) {
      localStorage.setItem('gamematch_refresh_token', refreshToken);
    }
  }

  public clearTokens() {
    if (typeof window === 'undefined') return;
    localStorage.removeItem('gamematch_token');
    localStorage.removeItem('gamematch_refresh_token');
  }

  private async request<T>(
    endpoint: string,
    options: RequestInit = {}
  ): Promise<T> {
    const token = this.getToken();
    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
      ...(options.headers as Record<string, string>),
    };

    if (token) {
      headers['Authorization'] = `Bearer ${token}`;
    }

    const apiBase = getApiBase();
    const response = await fetch(`${apiBase}${endpoint}`, {
      credentials: 'include',
      ...options,
      headers,
    });

    if (!response.ok) {
      let errorMsg = 'An error occurred';
      try {
        const errorData = await response.json();
        errorMsg = errorData?.error?.message || errorData?.detail || errorMsg;
      } catch {
        errorMsg = `HTTP Error ${response.status}: ${response.statusText}`;
      }
      throw new Error(errorMsg);
    }

    if (response.status === 204) {
      return {} as T;
    }

    return response.json();
  }

  // --- Auth Endpoints ---
  async signup(data: { email: string; password: string; display_name: string }): Promise<TokenResponse> {
    const res = await this.request<TokenResponse>('/auth/signup', {
      method: 'POST',
      body: JSON.stringify(data),
    });
    this.setTokens(res.access_token, res.refresh_token);
    return res;
  }

  async login(data: { email: string; password: string }): Promise<TokenResponse> {
    const res = await this.request<TokenResponse>('/auth/login', {
      method: 'POST',
      body: JSON.stringify(data),
    });
    this.setTokens(res.access_token, res.refresh_token);
    return res;
  }

  async loginWithGoogle(credential: string): Promise<TokenResponse> {
    const res = await this.request<TokenResponse>('/auth/google', {
      method: 'POST',
      body: JSON.stringify({ credential }),
    });
    this.setTokens(res.access_token, res.refresh_token);
    return res;
  }

  async getMe(): Promise<User> {
    return this.request<User>('/auth/me');
  }

  async logout(): Promise<void> {
    try {
      await this.request('/auth/logout', { method: 'POST' });
    } catch {}
    this.clearTokens();
  }

  // --- Games Endpoints ---
  async searchGames(params: {
    q?: string;
    genres?: string[];
    platforms?: string[];
    max_price?: number;
    min_critic_score?: number;
    sort_by?: string;
    page?: number;
    page_size?: number;
  }): Promise<PaginatedGames> {
    const searchParams = new URLSearchParams();
    if (params.q) searchParams.set('q', params.q);
    if (params.genres && params.genres.length > 0) {
      params.genres.forEach((g) => searchParams.append('genres', g));
    }
    if (params.platforms && params.platforms.length > 0) {
      params.platforms.forEach((p) => searchParams.append('platforms', p));
    }
    if (params.max_price !== undefined) searchParams.set('max_price', params.max_price.toString());
    if (params.min_critic_score !== undefined) searchParams.set('min_critic_score', params.min_critic_score.toString());
    if (params.sort_by) searchParams.set('sort_by', params.sort_by);
    if (params.page) searchParams.set('page', params.page.toString());
    if (params.page_size) searchParams.set('page_size', params.page_size.toString());

    return this.request<PaginatedGames>(`/games/search?${searchParams.toString()}`);
  }

  async getTrendingGames(limit = 8): Promise<Game[]> {
    return this.request<Game[]>(`/games/trending?limit=${limit}`);
  }

  async getGameByIdOrSlug(idOrSlug: string): Promise<Game> {
    return this.request<Game>(`/games/${idOrSlug}`);
  }

  async getGameStatus(idOrSlug: string): Promise<import('./types').GameEnrichmentStatus> {
    return this.request<import('./types').GameEnrichmentStatus>(`/games/${idOrSlug}/status`);
  }

  async getGameMedia(gameIdOrSlug: string): Promise<import('./types').GameMediaGallery> {
    return this.request<import('./types').GameMediaGallery>(`/games/${gameIdOrSlug}/media`);
  }

  async syncGameMedia(gameIdOrSlug: string, force = false): Promise<import('./types').GameMediaGallery> {
    return this.request<import('./types').GameMediaGallery>(`/games/${gameIdOrSlug}/sync-media?force=${force}`, {
      method: 'POST',
    });
  }


  // --- Ratings Endpoints ---
  async submitRating(data: {
    game_id: string;
    overall_rating: number;
    dimension_ratings?: Record<string, number>;
    review_text?: string;
    playtime_hours?: number;
  }): Promise<Rating> {
    return this.request<Rating>('/ratings', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async submitBatchRatings(ratings: Array<{
    game_id: string;
    overall_rating: number;
    dimension_ratings?: Record<string, number>;
    review_text?: string;
  }>): Promise<Rating[]> {
    return this.request<Rating[]>('/ratings/batch', {
      method: 'POST',
      body: JSON.stringify({ ratings }),
    });
  }

  async getUserRatings(): Promise<RatingWithGame[]> {
    return this.request<RatingWithGame[]>('/ratings');
  }

  async deleteRating(gameId: string): Promise<void> {
    return this.request<void>(`/ratings/${gameId}`, { method: 'DELETE' });
  }

  // --- Recommendations Endpoints ---
  async getRecommendations(params: {
    strategy?: string;
    seed_game_id?: string;
    platforms?: string[];
    genres?: string[];
    max_content_rating?: string;
    max_price?: number;
    exclude_seen?: boolean;
    exclude_owned?: boolean;
    limit?: number;
  } = {}): Promise<RecommendationList> {
    const searchParams = new URLSearchParams();
    if (params.strategy) searchParams.set('strategy', params.strategy);
    if (params.seed_game_id) searchParams.set('seed_game_id', params.seed_game_id);
    if (params.platforms && params.platforms.length > 0) {
      params.platforms.forEach((p) => searchParams.append('platforms', p));
    }
    if (params.genres && params.genres.length > 0) {
      params.genres.forEach((g) => searchParams.append('genres', g));
    }
    if (params.max_content_rating) searchParams.set('max_content_rating', params.max_content_rating);
    if (params.max_price !== undefined) searchParams.set('max_price', params.max_price.toString());
    if (params.exclude_seen !== undefined) searchParams.set('exclude_seen', params.exclude_seen.toString());
    if (params.exclude_owned !== undefined) searchParams.set('exclude_owned', params.exclude_owned.toString());
    if (params.limit) searchParams.set('limit', params.limit.toString());

    return this.request<RecommendationList>(`/recommendations?${searchParams.toString()}`);
  }

  async getGameExplanation(
    gameId: string,
    spoilers = false,
    tone = 'balanced'
  ): Promise<{
    game: Game;
    score: number;
    confidence: number;
    confidence_label: string;
    positive_dimensions: any[];
    negative_dimensions: any[];
    supporting_features: string[];
    explanation: AIExplanationPayload;
  }> {
    return this.request(`/recommendations/${gameId}/explain?spoilers=${spoilers}&tone=${tone}`);
  }

  async submitFeedback(recommendationId: string, feedback: string): Promise<{ success: boolean }> {
    return this.request(`/recommendations/${recommendationId}/feedback`, {
      method: 'POST',
      body: JSON.stringify({ feedback }),
    });
  }

  // --- Taste Quiz & Telemetry Endpoints ---
  async getQuizQuestions(): Promise<import('./types').QuizQuestion[]> {
    return this.request<import('./types').QuizQuestion[]>('/quiz/questions');
  }

  async submitQuiz(answers: Record<string, any>): Promise<any> {
    return this.request('/quiz/submit', {
      method: 'POST',
      body: JSON.stringify(answers),
    });
  }

  async logInteraction(
    gameId: string | null,
    interactionType: string,
    properties: Record<string, any> = {}
  ): Promise<any> {
    try {
      return await this.request('/interactions', {
        method: 'POST',
        body: JSON.stringify({
          game_id: gameId,
          interaction_type: interactionType,
          properties,
        }),
      });
    } catch {
      // Non-blocking telemetry
    }
  }

  // --- Compare Endpoints ---
  async compareGames(gameIds: string[]): Promise<CompareResponse> {
    return this.request<CompareResponse>('/compare', {
      method: 'POST',
      body: JSON.stringify({ game_ids: gameIds }),
    });
  }

  // --- Profile Endpoints ---
  async getTasteProfile(): Promise<TasteProfile> {
    return this.request<TasteProfile>('/profile/taste-profile');
  }

  async updatePreferences(data: {
    display_name?: string;
    custom_dimension_weights?: Record<string, number>;
    steam_id?: string;
  }): Promise<User> {
    return this.request<User>('/profile/preferences', {
      method: 'PUT',
      body: JSON.stringify(data),
    });
  }

  // --- Wishlist Endpoints ---
  async getWishlist(): Promise<Array<{ id: string; game_id: string; notify_on_sale: boolean; target_price?: number; game?: Game; created_at: string }>> {
    return this.request('/wishlist');
  }

  async addToWishlist(gameId: string): Promise<{ id: string; game_id: string; status: string }> {
    return this.request(`/wishlist/${gameId}`, { method: 'POST' });
  }

  async removeFromWishlist(gameId: string): Promise<void> {
    return this.request<void>(`/wishlist/${gameId}`, { method: 'DELETE' });
  }

  // --- Admin Ingestion Endpoints ---
  async getIngestionStats(): Promise<import('./types').CatalogueStats> {
    return this.request<import('./types').CatalogueStats>('/admin/ingestion/stats');
  }

  async getIngestionJobs(limit = 20): Promise<Array<{
    id: string;
    provider: string;
    job_type: string;
    status: string;
    last_cursor?: string;
    processed_count: number;
    imported_count: number;
    failed_count: number;
    error_message?: string;
    metadata_stats?: Record<string, any>;
    started_at?: string;
    completed_at?: string;
    created_at: string;
  }>> {
    return this.request(`/admin/ingestion/jobs?limit=${limit}`);
  }

  async startDiscoveryImport(): Promise<any> {
    return this.request('/admin/ingestion/jobs/start', {
      method: 'POST',
      body: JSON.stringify({}),
    });
  }

  async resumeDiscoveryImport(): Promise<any> {
    return this.request('/admin/ingestion/jobs/resume', {
      method: 'POST',
    });
  }

  async pauseImportJobs(): Promise<{ message: string; paused_count: number }> {
    return this.request('/admin/ingestion/jobs/pause', {
      method: 'POST',
    });
  }

  async retryFailedGames(): Promise<{ message: string; requeued_count: number }> {
    return this.request('/admin/ingestion/jobs/retry-failed', {
      method: 'POST',
    });
  }

  async refreshCatalogue(): Promise<any> {
    return this.request('/admin/ingestion/jobs/refresh', {
      method: 'POST',
    });
  }

  async enrichPendingBatch(batchSize = 50): Promise<{ enriched: number; failed: number; total_processed: number }> {
    return this.request(`/admin/ingestion/enrich-batch?batch_size=${batchSize}`, {
      method: 'POST',
    });
  }

  async getCatalogueHealthCheck(): Promise<any> {
    return this.request('/admin/ingestion/health-check');
  }

  async rebuildFeatureVectors(): Promise<{ rebuilt_count: number }> {
    return this.request('/admin/ingestion/rebuild-vectors', {
      method: 'POST',
    });
  }

  // --- AI Companion Chat Endpoints ---
  async getConversations(): Promise<ChatConversation[]> {
    return this.request<ChatConversation[]>('/chat/conversations');
  }

  async createConversation(title?: string, contextGameId?: string): Promise<ChatConversation> {
    return this.request<ChatConversation>('/chat/conversations', {
      method: 'POST',
      body: JSON.stringify({ title, context_game_id: contextGameId }),
    });
  }

  async getConversation(id: string): Promise<ChatConversation> {
    return this.request<ChatConversation>(`/chat/conversations/${id}`);
  }

  async renameConversation(id: string, title: string): Promise<ChatConversation> {
    return this.request<ChatConversation>(`/chat/conversations/${id}`, {
      method: 'PATCH',
      body: JSON.stringify({ title }),
    });
  }

  async updateConversation(
    id: string,
    data: { title?: string; spoiler_preference?: 'none' | 'minor' | 'full'; active_game_id?: string }
  ): Promise<ChatConversation> {
    return this.request<ChatConversation>(`/chat/conversations/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    });
  }

  async deleteConversation(id: string): Promise<void> {
    return this.request<void>(`/chat/conversations/${id}`, {
      method: 'DELETE',
    });
  }

  async sendChatMessageStream(
    conversationId: string,
    content: string,
    callbacks: {
      onToken: (token: string) => void;
      onToolStart?: (tool: string, args: any) => void;
      onToolDone?: (tool: string, result: any) => void;
      onGames?: (games: any[]) => void;
      onDone?: (data: any) => void;
    },
    options?: {
      activeGameId?: string;
    }
  ): Promise<void> {
    const token = this.getToken();
    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
    };
    if (token) {
      headers['Authorization'] = `Bearer ${token}`;
    }

    const apiBase = getApiBase();
    const response = await fetch(`${apiBase}/chat/conversations/${conversationId}/messages`, {
      method: 'POST',
      credentials: 'include',
      headers,
      body: JSON.stringify({
        content,
        active_game_id: options?.activeGameId,
      }),
    });

    if (!response.ok) {
      const err = await response.text();
      throw new Error(err || 'Failed to stream chat message');
    }

    const reader = response.body?.getReader();
    if (!reader) return;

    const decoder = new TextDecoder();
    let buffer = '';

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split('\n');
      buffer = lines.pop() || '';

      for (const line of lines) {
        if (line.startsWith('data: ')) {
          try {
            const data = JSON.parse(line.slice(6));
            if (data.type === 'token') {
              callbacks.onToken(data.content);
            } else if (data.type === 'tool_start') {
              callbacks.onToolStart?.(data.tool, data.args);
            } else if (data.type === 'tool_done') {
              callbacks.onToolDone?.(data.tool, data.result);
            } else if (data.type === 'games') {
              callbacks.onGames?.(data.games);
            } else if (data.type === 'done') {
              callbacks.onDone?.(data);
            }
          } catch (e) {
            console.error('Error parsing SSE event', e);
          }
        }
      }
    }
  }

  async sendChatFeedback(gameId: string, feedbackType: string): Promise<any> {
    return this.request('/chat/feedback', {
      method: 'POST',
      body: JSON.stringify({ game_id: gameId, feedback_type: feedbackType }),
    });
  }

  // --- Analytics ---
  async track(eventName: string, properties: Record<string, any> = {}): Promise<void> {
    try {
      await this.request('/analytics/event', {
        method: 'POST',
        body: JSON.stringify({ event_name: eventName, properties }),
      });
    } catch {
      // Non-blocking telemetry
    }
  }
}

export const api = new ApiClient();

