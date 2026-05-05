import axios from 'axios';

const API ="https://docflow-access-1.preview.emergentagent.com";

export const chatbotService = {
  // Chatbots
  listBots: async () => {
    const response = await axios.get(`${API}/api/chatbot-manager/bots`);
    return response.data;
  },

  getBot: async (botId) => {
    const response = await axios.get(`${API}/api/chatbot-manager/bots/${botId}`);
    return response.data;
  },

  createBot: async (botData) => {
    const response = await axios.post(`${API}/api/chatbot-manager/bots`, botData);
    return response.data;
  },

  updateBot: async (botId, botData) => {
    const response = await axios.put(`${API}/api/chatbot-manager/bots/${botId}`, botData);
    return response.data;
  },

  deleteBot: async (botId) => {
    const response = await axios.delete(`${API}/api/chatbot-manager/bots/${botId}`);
    return response.data;
  },

  duplicateBot: async (botId) => {
    const response = await axios.post(`${API}/api/chatbot-manager/bots/${botId}/duplicate`);
    return response.data;
  },

  toggleBotStatus: async (botId) => {
    const response = await axios.patch(`${API}/api/chatbot-manager/bots/${botId}/toggle-status`);
    return response.data;
  },

  getBotMetrics: async (botId, days = 7) => {
    const response = await axios.get(`${API}/api/chatbot-manager/bots/${botId}/metrics?days=${days}`);
    return response.data;
  },

  // Conversations
  createConversation: async (data) => {
    const response = await axios.post(`${API}/api/chatbot-manager/conversations`, data);
    return response.data;
  },

  getConversation: async (conversationId) => {
    const response = await axios.get(`${API}/api/chatbot-manager/conversations/${conversationId}`);
    return response.data;
  },

  listBotConversations: async (botId, limit = 50, status = null) => {
    let url = `${API}/api/chatbot-manager/bots/${botId}/conversations?limit=${limit}`;
    if (status) url += `&status=${status}`;
    const response = await axios.get(url);
    return response.data;
  },

  sendMessage: async (conversationId, content) => {
    const response = await axios.post(
      `${API}/api/chatbot-manager/conversations/${conversationId}/messages`,
      { content }
    );
    return response.data;
  },

  updateConversationStatus: async (conversationId, status) => {
    const response = await axios.patch(
      `${API}/api/chatbot-manager/conversations/${conversationId}/status`,
      { status }
    );
    return response.data;
  },

  submitCSAT: async (conversationId, score) => {
    const response = await axios.post(
      `${API}/api/chatbot-manager/conversations/${conversationId}/csat`,
      { score }
    );
    return response.data;
  },

  searchConversations: async (query, botId = null, limit = 20) => {
    let url = `${API}/api/chatbot-manager/conversations/search?q=${query}&limit=${limit}`;
    if (botId) url += `&bot_id=${botId}`;
    const response = await axios.get(url);
    return response.data;
  },

  // Knowledge Sources
  addKnowledgeSource: async (botId, sourceType, name, config) => {
    const response = await axios.post(
      `${API}/api/chatbot-manager/bots/${botId}/knowledge-sources`,
      { source_type: sourceType, name, config }
    );
    return response.data;
  },

  uploadKnowledgeFile: async (botId, file) => {
    const formData = new FormData();
    formData.append('file', file);
    const response = await axios.post(
      `${API}/api/chatbot-manager/bots/${botId}/knowledge-sources/upload`,
      formData,
      { headers: { 'Content-Type': 'multipart/form-data' } }
    );
    return response.data;
  },

  reindexKnowledgeSource: async (botId, sourceId) => {
    const response = await axios.post(
      `${API}/api/chatbot-manager/bots/${botId}/knowledge-sources/${sourceId}/reindex`
    );
    return response.data;
  },

  deleteKnowledgeSource: async (botId, sourceId) => {
    const response = await axios.delete(
      `${API}/api/chatbot-manager/bots/${botId}/knowledge-sources/${sourceId}`
    );
    return response.data;
  },

  // ─────────────────────────────────────────────
  // Phase 5 — Skills
  // ─────────────────────────────────────────────
  listSkills: async (botId) => {
    const r = await axios.get(`${API}/api/chatbot-manager/bots/${botId}/skills`);
    return r.data;
  },
  createSkill: async (botId, data) => {
    const r = await axios.post(`${API}/api/chatbot-manager/bots/${botId}/skills`, data);
    return r.data;
  },
  updateSkill: async (botId, skillId, data) => {
    const r = await axios.put(`${API}/api/chatbot-manager/bots/${botId}/skills/${skillId}`, data);
    return r.data;
  },
  deleteSkill: async (botId, skillId) => {
    const r = await axios.delete(`${API}/api/chatbot-manager/bots/${botId}/skills/${skillId}`);
    return r.data;
  },

  // ─────────────────────────────────────────────
  // Phase 5 — Actions
  // ─────────────────────────────────────────────
  listActions: async (botId) => {
    const r = await axios.get(`${API}/api/chatbot-manager/bots/${botId}/actions`);
    return r.data;
  },
  createAction: async (botId, data) => {
    const r = await axios.post(`${API}/api/chatbot-manager/bots/${botId}/actions`, data);
    return r.data;
  },
  updateAction: async (botId, actionId, data) => {
    const r = await axios.put(`${API}/api/chatbot-manager/bots/${botId}/actions/${actionId}`, data);
    return r.data;
  },
  deleteAction: async (botId, actionId) => {
    const r = await axios.delete(`${API}/api/chatbot-manager/bots/${botId}/actions/${actionId}`);
    return r.data;
  },
  testAction: async (botId, actionId, payload = {}) => {
    const r = await axios.post(
      `${API}/api/chatbot-manager/bots/${botId}/actions/${actionId}/test`,
      { payload }
    );
    return r.data;
  },
  listActionLogs: async (botId, limit = 50) => {
    const r = await axios.get(
      `${API}/api/chatbot-manager/bots/${botId}/action-logs?limit=${limit}`
    );
    return r.data;
  },

  // ─────────────────────────────────────────────
  // Phase 5 — Handoff
  // ─────────────────────────────────────────────
  listHandoffEvents: async (botId, status = null, limit = 50) => {
    let url = `${API}/api/chatbot-manager/bots/${botId}/handoff-events?limit=${limit}`;
    if (status) url += `&handoff_status=${status}`;
    const r = await axios.get(url);
    return r.data;
  },
  resolveHandoffEvent: async (botId, eventId, resolutionStatus = 'resolved') => {
    const r = await axios.post(
      `${API}/api/chatbot-manager/bots/${botId}/handoff-events/${eventId}/resolve`,
      { resolution_status: resolutionStatus }
    );
    return r.data;
  },

  // ─────────────────────────────────────────────
  // Phase 5 — Governance
  // ─────────────────────────────────────────────
  requestReview: async (botId, notes = '') => {
    const r = await axios.post(
      `${API}/api/chatbot-manager/bots/${botId}/review/request`,
      { notes }
    );
    return r.data;
  },
  approveReview: async (botId, notes = '') => {
    const r = await axios.post(
      `${API}/api/chatbot-manager/bots/${botId}/review/approve`,
      { notes }
    );
    return r.data;
  },
  rejectReview: async (botId, notes = '') => {
    const r = await axios.post(
      `${API}/api/chatbot-manager/bots/${botId}/review/reject`,
      { notes }
    );
    return r.data;
  },
  listAuditLogs: async (botId, limit = 100) => {
    const r = await axios.get(
      `${API}/api/chatbot-manager/bots/${botId}/audit-logs?limit=${limit}`
    );
    return r.data;
  },

  // ─────────────────────────────────────────────
  // Phase 5 — Analytics summary
  // ─────────────────────────────────────────────
  getAnalyticsSummary: async (botId) => {
    const r = await axios.get(
      `${API}/api/chatbot-manager/bots/${botId}/analytics/summary`
    );
    return r.data;
  },

  // ─────────────────────────────────────────────
  // Phase 6 — Intent Flows (new builder)
  // ─────────────────────────────────────────────
  saveIntentFlow: async (botId, intentId, flowDefinition) => {
    const r = await axios.put(
      `${API}/api/chatbot-manager/bots/${botId}/intents/${intentId}/flow`,
      { flow_definition: flowDefinition }
    );
    return r.data;
  },
  // ─────────────────────────────────────────────
  // Phase 6 — Test Console
  // ─────────────────────────────────────────────
  testChat: async (botId, content, conversationId = null, prechatData = null) => {
    const body = { content };
    if (conversationId) body.conversation_id = conversationId;
    if (prechatData) body.prechat_data = prechatData;
    const r = await axios.post(`${API}/api/chatbot-manager/bots/${botId}/test-chat`, body);
    return r.data;
  },
  resetTestChat: async (botId, conversationId = null) => {
    const url = conversationId
      ? `${API}/api/chatbot-manager/bots/${botId}/test-chat/reset?conversation_id=${conversationId}`
      : `${API}/api/chatbot-manager/bots/${botId}/test-chat/reset`;
    const r = await axios.post(url);
    return r.data;
  },
};

export default chatbotService;
