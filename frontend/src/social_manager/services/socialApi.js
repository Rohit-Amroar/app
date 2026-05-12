/** Thin axios wrapper scoped to /api/social. */
import axios from 'axios';
const API = `${process.env.REACT_APP_BACKEND_URL}/api/social`;
const authHeader = () => ({ Authorization: `Bearer ${localStorage.getItem('token')}` });

export const socialApi = {
  home:          ()                  => axios.get(`${API}/home`,                       { headers: authHeader() }).then(r => r.data),
  connections:   ()                  => axios.get(`${API}/connections`,                { headers: authHeader() }).then(r => r.data),
  connect:       (p)                 => axios.post(`${API}/connections/${p}/connect`,  {}, { headers: authHeader() }).then(r => r.data),
  disconnect:    (id)                => axios.post(`${API}/connections/${id}/disconnect`, {}, { headers: authHeader() }).then(r => r.data),
  sync:          (id)                => axios.post(`${API}/connections/${id}/sync`,    {}, { headers: authHeader() }).then(r => r.data),
  posts:         (params = {})       => axios.get(`${API}/posts`,                      { headers: authHeader(), params }).then(r => r.data),
  createPost:    (payload)           => axios.post(`${API}/posts`, payload,            { headers: authHeader() }).then(r => r.data),
  calendar:      (params = {})       => axios.get(`${API}/calendar`,                   { headers: authHeader(), params }).then(r => r.data),
  inbox:         (params = {})       => axios.get(`${API}/inbox`,                      { headers: authHeader(), params }).then(r => r.data),
  trends:        ()                  => axios.get(`${API}/trends`,                     { headers: authHeader() }).then(r => r.data),
  adsOverview:   ()                  => axios.get(`${API}/ads/overview`,               { headers: authHeader() }).then(r => r.data),
  campaigns:     ()                  => axios.get(`${API}/ads/campaigns`,              { headers: authHeader() }).then(r => r.data),
  adGroups:      (params = {})       => axios.get(`${API}/ads/ad-groups`,              { headers: authHeader(), params }).then(r => r.data),
  ads:           ()                  => axios.get(`${API}/ads/ads`,                    { headers: authHeader() }).then(r => r.data),
  creatives:     ()                  => axios.get(`${API}/ads/creatives`,              { headers: authHeader() }).then(r => r.data),
  audiences:     ()                  => axios.get(`${API}/ads/audiences`,              { headers: authHeader() }).then(r => r.data),
  adLeads:       ()                  => axios.get(`${API}/ads/leads`,                  { headers: authHeader() }).then(r => r.data),
  rules:         ()                  => axios.get(`${API}/ads/rules`,                  { headers: authHeader() }).then(r => r.data),
  analyticsOrganic:     () => axios.get(`${API}/analytics/organic`,     { headers: authHeader() }).then(r => r.data),
  analyticsPaid:        () => axios.get(`${API}/analytics/paid`,        { headers: authHeader() }).then(r => r.data),
  analyticsPlatforms:   () => axios.get(`${API}/analytics/platforms`,   { headers: authHeader() }).then(r => r.data),
  analyticsSentiment:   () => axios.get(`${API}/analytics/sentiment`,   { headers: authHeader() }).then(r => r.data),
  analyticsEngagement:  () => axios.get(`${API}/analytics/engagement`,  { headers: authHeader() }).then(r => r.data),
  analyticsContent:     () => axios.get(`${API}/analytics/content`,     { headers: authHeader() }).then(r => r.data),
  analyticsAttribution: () => axios.get(`${API}/analytics/attribution`, { headers: authHeader() }).then(r => r.data),
  reports:    () => axios.get(`${API}/reports`,    { headers: authHeader() }).then(r => r.data),
  dashboards: () => axios.get(`${API}/dashboards`, { headers: authHeader() }).then(r => r.data),
  approvals:  () => axios.get(`${API}/approvals`,  { headers: authHeader() }).then(r => r.data),
  automations:() => axios.get(`${API}/automations`,{ headers: authHeader() }).then(r => r.data),
  media:      () => axios.get(`${API}/media`,      { headers: authHeader() }).then(r => r.data),
  leads:      () => axios.get(`${API}/leads`,      { headers: authHeader() }).then(r => r.data),
  settings:   () => axios.get(`${API}/settings`,   { headers: authHeader() }).then(r => r.data),
};
