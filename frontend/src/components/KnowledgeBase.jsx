import React, { useState, useEffect } from 'react';
import { ragQuery, ragSearch, ragStats } from '../api';

export default function KnowledgeBase() {
  const [query, setQuery] = useState('');
  const [useNova, setUseNova] = useState(true);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [stats, setStats] = useState(null);
  const [activeTab, setActiveTab] = useState('query');

  useEffect(() => {
    ragStats().then(setStats).catch(() => {});
  }, []);

  const handleQuery = async (e) => {
    e.preventDefault();
    if (!query.trim()) return;
    setLoading(true);
    try {
      const data = activeTab === 'query'
        ? await ragQuery(query, useNova, 5)
        : await ragSearch(query, 5);
      setResult(data);
    } catch (err) {
      setResult({ error: err.message });
    }
    setLoading(false);
  };

  const presetQueries = [
    'What are SA-8 Gecko radar specifications and engagement envelope?',
    'How to plan drone route through contested airspace with terrain masking?',
    'What are the abort criteria for a UAS mission?',
    'Electronic warfare countermeasures for GPS jamming',
    'OAKOC terrain analysis for drone operations',
    'Battery management doctrine for UAV RTB decisions',
  ];

  return (
    <div className="kb-container">
      <div className="panel-header">RAG Knowledge Base -- Military Doctrine</div>

      {stats && (
        <div className="kb-stats-bar">
          <span>Chunks: <b className="kb-stat-val accent">{stats.total_chunks}</b></span>
          <span>FAISS: <b className={`kb-stat-val ${stats.faiss_index_loaded ? 'success' : 'warning'}`}>{stats.faiss_index_loaded ? 'Active' : 'TF-IDF Only'}</b></span>
          <span>Vocab: <b className="kb-stat-val">{stats.vocabulary_size}</b></span>
          <span>Sources: <b className="kb-stat-val">{stats.sources?.join(', ')}</b></span>
        </div>
      )}

      <div className="kb-tab-bar">
        {['query', 'search'].map(tab => (
          <button
            key={tab}
            className={`kb-tab ${activeTab === tab ? 'active' : ''}`}
            onClick={() => { setActiveTab(tab); setResult(null); }}
          >
            {tab === 'query' ? 'AI QUERY' : 'DOC SEARCH'}
          </button>
        ))}
      </div>

      <form onSubmit={handleQuery} className="kb-form">
        <textarea
          className="intel-input"
          value={query}
          onChange={e => setQuery(e.target.value)}
          placeholder={activeTab === 'query'
            ? 'Ask a doctrine question (e.g., "What is the engagement range of SA-11 Buk?")'
            : 'Search knowledge base (e.g., "terrain masking radar avoidance")'}
          rows={3}
        />
        <div className="kb-form-actions">
          <button
            type="submit"
            disabled={loading || !query.trim()}
            className="intel-btn"
          >
            {loading && <span className="spinner" />}
            {loading ? 'Processing...' : activeTab === 'query' ? 'Query Doctrine' : 'Search'}
          </button>
          {activeTab === 'query' && (
            <label className="kb-nova-toggle">
              <input
                type="checkbox"
                checked={useNova}
                onChange={e => setUseNova(e.target.checked)}
              />
              Nova AI Synthesis
            </label>
          )}
        </div>
      </form>

      <div className="kb-presets">
        {presetQueries.map((pq, i) => (
          <button key={i} className="kb-preset-btn" onClick={() => setQuery(pq)}>
            {pq.length > 50 ? pq.slice(0, 50) + '...' : pq}
          </button>
        ))}
      </div>

      {result && (
        <div className="kb-result">
          {result.error ? (
            <div className="intel-error">Error: {result.error}</div>
          ) : activeTab === 'query' ? (
            <div className="kb-query-result">
              <div className="kb-result-header">
                <span className="kb-result-type">
                  {result.nova_used ? 'NOVA AI SYNTHESIS' : 'RAW DOCTRINE RETRIEVAL'}
                </span>
                <span className="kb-result-count">{result.sources?.length || 0} sources</span>
              </div>
              <div className="analysis-output">{result.answer}</div>
              {result.sources?.length > 0 && (
                <div className="kb-sources">
                  <div className="kb-sources-label">SOURCES</div>
                  {result.sources.map((s, i) => (
                    <div key={i} className="kb-source-row">
                      <span className="kb-src-name">{s.source.replace(/_/g, ' ')}</span>
                      <span className="kb-src-heading">{s.heading || 'General'}</span>
                      <span className="kb-src-score">({(s.score * 100).toFixed(0)}% match)</span>
                      <span className="kb-src-method">[{s.method}]</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ) : (
            <div className="kb-search-result">
              <div className="kb-result-type">{result.count || 0} MATCHING CHUNKS</div>
              {result.results?.map((r, i) => (
                <div key={i} className="kb-chunk">
                  <div className="kb-chunk-header">
                    <span className="kb-chunk-source">
                      {r.source?.replace(/_/g, ' ')} -- {r.heading || 'General'}
                    </span>
                    <span className="kb-chunk-score">
                      {(r.score * 100).toFixed(0)}% | {r.retrieval_method}
                    </span>
                  </div>
                  <div className="kb-chunk-text">{r.text}</div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
