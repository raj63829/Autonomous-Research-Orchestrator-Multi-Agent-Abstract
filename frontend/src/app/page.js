"use client";

import { useState, useEffect, useRef } from "react";
import {
  Search, Play, Loader2, FileText, CheckCircle2,
  Database, GitBranch, Shield, Sparkles, BookOpen, Quote, Download,
  ChevronRight, History, Terminal, Menu, X, ArrowUpRight, Globe
} from "lucide-react";

// ---------------------------------------------------------------------------
// Minimal inline Markdown → JSX renderer (no external deps)
// Handles: # headings, **bold**, *italic*, [text](url), - bullets, numbered lists, ---
// ---------------------------------------------------------------------------
function MarkdownRenderer({ content }) {
  if (!content) return null;

  const lines = content.split("\n");
  const elements = [];
  let listBuffer = [];
  let listType = null; // "ul" | "ol"

  const flushList = () => {
    if (listBuffer.length === 0) return;
    const Tag = listType === "ol" ? "ol" : "ul";
    elements.push(
      <Tag key={elements.length} className={listType === "ol" ? "list-decimal pl-5 space-y-1 my-2" : "list-disc pl-5 space-y-1 my-2"}>
        {listBuffer.map((item, i) => (
          <li key={i} className="text-zinc-300 text-sm leading-relaxed">
            <InlineMarkdown text={item} />
          </li>
        ))}
      </Tag>
    );
    listBuffer = [];
    listType = null;
  };

  lines.forEach((line, i) => {
    const trimmed = line.trimEnd();
    if (/^# (.+)/.test(trimmed)) {
      flushList();
      elements.push(<h1 key={i} className="text-2xl font-bold text-white mt-6 mb-3 pb-2 border-b border-zinc-700">{trimmed.slice(2)}</h1>);
    } else if (/^## (.+)/.test(trimmed)) {
      flushList();
      elements.push(<h2 key={i} className="text-lg font-bold text-indigo-300 mt-5 mb-2">{trimmed.slice(3)}</h2>);
    } else if (/^### (.+)/.test(trimmed)) {
      flushList();
      elements.push(<h3 key={i} className="text-base font-semibold text-zinc-100 mt-4 mb-1">{trimmed.slice(4)}</h3>);
    } else if (/^[-*] (.+)/.test(trimmed)) {
      if (listType && listType !== "ul") flushList();
      listType = "ul";
      listBuffer.push(trimmed.slice(2));
    } else if (/^\d+\. (.+)/.test(trimmed)) {
      if (listType && listType !== "ol") flushList();
      listType = "ol";
      listBuffer.push(trimmed.replace(/^\d+\. /, ""));
    } else if (trimmed === "---") {
      flushList();
      elements.push(<hr key={i} className="border-zinc-700/60 my-4" />);
    } else if (trimmed === "") {
      flushList();
      elements.push(<div key={i} className="h-2" />);
    } else {
      flushList();
      elements.push(
        <p key={i} className="text-zinc-300 text-sm leading-relaxed">
          <InlineMarkdown text={trimmed} />
        </p>
      );
    }
  });
  flushList();

  return <div className="space-y-1">{elements}</div>;
}

function InlineMarkdown({ text }) {
  const parts = [];
  let remaining = text;
  let key = 0;

  while (remaining.length > 0) {
    const boldMatch = remaining.match(/^(.*?)\*\*(.+?)\*\*/s);
    const italicMatch = remaining.match(/^(.*?)\*(.+?)\*/s);
    const linkMatch = remaining.match(/^(.*?)\[([^\]]+)\]\(([^)]+)\)/s);

    const candidates = [
      boldMatch && { type: "bold", prefix: boldMatch[1], inner: boldMatch[2], full: boldMatch[0] },
      italicMatch && { type: "italic", prefix: italicMatch[1], inner: italicMatch[2], full: italicMatch[0] },
      linkMatch && { type: "link", prefix: linkMatch[1], inner: linkMatch[2], href: linkMatch[3], full: linkMatch[0] },
    ].filter(Boolean);

    if (candidates.length === 0) {
      parts.push(<span key={key++}>{remaining}</span>);
      break;
    }

    const best = candidates.reduce((a, b) => a.prefix.length <= b.prefix.length ? a : b);
    if (best.prefix) parts.push(<span key={key++}>{best.prefix}</span>);

    if (best.type === "bold") {
      parts.push(<strong key={key++} className="text-white font-semibold">{best.inner}</strong>);
    } else if (best.type === "italic") {
      parts.push(<em key={key++} className="text-zinc-300 italic">{best.inner}</em>);
    } else if (best.type === "link") {
      parts.push(
        <a key={key++} href={best.href} target="_blank" rel="noreferrer"
          className="text-indigo-400 hover:text-indigo-300 underline underline-offset-2">
          {best.inner}
        </a>
      );
    }
    remaining = remaining.slice(best.full.length);
  }
  return <>{parts}</>;
}

// ---------------------------------------------------------------------------
// Main Page Component
// ---------------------------------------------------------------------------
export default function Home() {
  const [query, setQuery] = useState("");
  const [isRunning, setIsRunning] = useState(false);
  const [activeNode, setActiveNode] = useState(null);
  const [logs, setLogs] = useState([]);
  const [confidence, setConfidence] = useState(null);
  const [tasks, setTasks] = useState([]);
  const [report, setReport] = useState(null);
  const [activeTab, setActiveTab] = useState("summary");
  const [history, setHistory] = useState([]);
  const [sidebarOpen, setSidebarOpen] = useState(true);

  const [nodes, setNodes] = useState({
    planner: "idle", search: "idle", academic: "idle", github: "idle",
    verify: "idle", memory: "idle", summarize: "idle", citation: "idle", report: "idle"
  });

  const logEndRef = useRef(null);

  const fetchHistory = async () => {
    try {
      const res = await fetch("http://localhost:8000/api/research/history");
      if (res.ok) {
        const data = await res.json();
        setHistory(data.history || []);
      }
    } catch (err) {
      console.error("Failed to load history:", err);
    }
  };

  useEffect(() => { fetchHistory(); }, []);
  useEffect(() => { logEndRef.current?.scrollIntoView({ behavior: "smooth" }); }, [logs]);

  const handleStartResearch = (e) => {
    e.preventDefault();
    if (!query.trim() || isRunning) return;

    setIsRunning(true);
    setLogs([]);
    setReport(null);
    setConfidence(null);
    setTasks([]);
    setActiveTab("summary");
    setNodes({
      planner: "idle", search: "idle", academic: "idle", github: "idle",
      verify: "idle", memory: "idle", summarize: "idle", citation: "idle", report: "idle"
    });

    const encodedQuery = encodeURIComponent(query);
    const eventSource = new EventSource(`http://localhost:8000/api/research/stream?query=${encodedQuery}`);

    eventSource.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);

        if (data.event === "start") {
          setLogs(prev => [...prev, { type: "system", text: data.message, time: new Date().toLocaleTimeString() }]);
        } else if (data.event === "node_complete") {
          const node = data.node;
          const update = data.update;

          // save_memory is a silent housekeeping step
          if (node !== "save_memory") {
            setLogs(prev => [...prev, { type: "info", text: data.message, time: new Date().toLocaleTimeString() }]);
          }

          setNodes(prev => {
            const next = { ...prev };
            if (node === "planner") {
              next.planner = "completed"; next.search = "running"; next.academic = "running"; next.github = "running";
              if (update.tasks) setTasks(update.tasks);
            } else if (node === "search") {
              next.search = "completed";
            } else if (node === "academic") {
              next.academic = "completed";
            } else if (node === "github") {
              next.github = "completed";
            } else if (node === "retry_node") {
              next.search = "running"; next.academic = "running"; next.github = "running";
            } else if (node === "verify") {
              next.verify = "completed";
              if (update.confidence !== undefined) setConfidence(update.confidence);
              next.memory = "running";
            } else if (node === "memory") {
              next.memory = "completed"; next.summarize = "running";
            } else if (node === "summarize") {
              next.summarize = "completed"; next.citation = "running";
            } else if (node === "citation") {
              next.citation = "completed"; next.report = "running";
            } else if (node === "report") {
              next.report = "completed";
              if (update.confidence !== undefined && update.confidence !== null) setConfidence(update.confidence);
              setReport({
                markdown: update.report_markdown,
                summary: update.summary,
                webResults: update.web_results || [],
                papers: update.papers || [],
                repos: update.github_repos || [],
                citations: update.citations || [],
                reportPath: update.report_path,
                pdfPath: update.report_pdf_path,
                docxPath: update.report_docx_path,
                confidence: update.confidence
              });
            }
            return next;
          });

          setActiveNode(node);
        } else if (data.event === "complete") {
          setLogs(prev => [...prev, { type: "success", text: data.message, time: new Date().toLocaleTimeString() }]);
          setIsRunning(false);
          setActiveNode(null);
          eventSource.close();
          fetchHistory();
        } else if (data.event === "error") {
          setLogs(prev => [...prev, { type: "error", text: data.message, time: new Date().toLocaleTimeString() }]);
          setIsRunning(false);
          setActiveNode(null);
          eventSource.close();
        }
      } catch (err) {
        console.error("SSE parse error:", err);
      }
    };

    eventSource.onerror = () => {
      setLogs(prev => [...prev, { type: "error", text: "SSE connection closed unexpectedly.", time: new Date().toLocaleTimeString() }]);
      setIsRunning(false);
      eventSource.close();
    };
  };

  const handleDownload = (path) => {
    if (!path) return;
    window.open(`http://localhost:8000/api/reports/download?path=${encodeURIComponent(path)}`, "_blank");
  };

  const loadFromHistory = (pastItem) => {
    setQuery(pastItem.query);
    setReport({
      summary: pastItem.summary,
      markdown: `### Historical Report: ${pastItem.query}\n\n${pastItem.summary}\n\n*Run fresh research to generate an updated report.*`,
      webResults: [], papers: [], repos: [], citations: []
    });
  };

  const getNodeColor = (status) => {
    switch (status) {
      case "running":   return "border-blue-500 text-blue-400 bg-blue-500/10 shadow-[0_0_15px_rgba(59,130,246,0.3)] animate-pulse";
      case "completed": return "border-emerald-500 text-emerald-400 bg-emerald-500/10";
      case "failed":    return "border-rose-500 text-rose-400 bg-rose-500/10";
      default:          return "border-zinc-800 text-zinc-500 bg-zinc-900/50";
    }
  };

  const confidenceBadge = (score) => {
    if (score === null || score === undefined) return "";
    if (score >= 80) return "text-emerald-400 bg-emerald-500/10 border-emerald-500/30";
    if (score >= 60) return "text-amber-400 bg-amber-500/10 border-amber-500/30";
    return "text-rose-400 bg-rose-500/10 border-rose-500/30";
  };

  const TABS = [
    { id: "summary",   label: "Executive Summary" },
    { id: "web",       label: `Web Sources (${report?.webResults?.length || 0})` },
    { id: "papers",    label: `Academic Papers (${report?.papers?.length || 0})` },
    { id: "repos",     label: `GitHub Code (${report?.repos?.length || 0})` },
    { id: "citations", label: `Citations (${report?.citations?.length || 0})` },
    { id: "full",      label: "Full Report" },
  ];

  return (
    <div className="flex h-screen bg-[#07090e] text-zinc-100 font-sans overflow-hidden">

      {/* ── SIDEBAR: Research Archive ── */}
      <aside className={`bg-[#0b0e14] border-r border-zinc-800/80 flex flex-col transition-all duration-300 ${sidebarOpen ? "w-80" : "w-0"} overflow-hidden z-20`}>
        <div className="p-4 border-b border-zinc-800/80 flex items-center justify-between">
          <div className="flex items-center gap-2 text-indigo-400 font-semibold tracking-wide">
            <History className="h-5 w-5" />
            <span>Research Archive</span>
          </div>
          <button onClick={() => setSidebarOpen(false)} className="text-zinc-400 hover:text-zinc-100">
            <X className="h-5 w-5" />
          </button>
        </div>
        <div className="flex-1 overflow-y-auto p-4 space-y-3">
          {history.length === 0 ? (
            <p className="text-zinc-500 text-sm text-center py-8">No past runs archived yet.</p>
          ) : (
            history.map((item, idx) => (
              <div key={idx} onClick={() => loadFromHistory(item)}
                className="p-3 bg-[#111622] hover:bg-[#1a2030] rounded-xl border border-zinc-800 hover:border-zinc-700 cursor-pointer transition-all group">
                <div className="flex justify-between items-start gap-2">
                  <p className="text-sm font-medium text-zinc-200 group-hover:text-indigo-300 truncate w-full">{item.query}</p>
                  <ArrowUpRight className="h-4 w-4 text-zinc-500 group-hover:text-indigo-400 shrink-0 opacity-0 group-hover:opacity-100 transition-opacity" />
                </div>
                <p className="text-xs text-zinc-500 line-clamp-2 mt-1">{item.summary}</p>
              </div>
            ))
          )}
        </div>
      </aside>

      {/* ── MAIN ── */}
      <div className="flex-1 flex flex-col overflow-hidden relative">

        {!sidebarOpen && (
          <button onClick={() => setSidebarOpen(true)}
            className="absolute left-4 top-4 z-10 p-2 bg-[#111622] border border-zinc-800 rounded-xl hover:bg-[#1a2030] transition-colors">
            <Menu className="h-5 w-5 text-indigo-400" />
          </button>
        )}

        {/* ── HEADER ── */}
        <header className="py-4 px-6 md:px-12 border-b border-zinc-800/80 flex items-center justify-between bg-[#07090e]/80 backdrop-blur-md">
          <div className="flex items-center gap-3 pl-8 md:pl-0">
            <div className="h-9 w-9 bg-gradient-to-tr from-indigo-600 to-violet-500 rounded-xl flex items-center justify-center shadow-lg shadow-indigo-500/20">
              <Sparkles className="h-5 w-5 text-white" />
            </div>
            <h1 className="text-lg font-bold tracking-tight text-white flex items-center gap-2">
              Antigravity Orchestrator
              <span className="text-[10px] font-medium bg-indigo-500/20 text-indigo-400 px-2 py-0.5 rounded-full border border-indigo-500/20">
                Multi-Agent v1.0
              </span>
            </h1>
          </div>
          <div className="text-xs text-zinc-400 hidden sm:block">
            Connected to <strong>FastAPI Backend</strong>
          </div>
        </header>

        {/* ── SCROLLABLE WORKSPACE ── */}
        <main className="flex-1 overflow-y-auto p-6 md:p-10 space-y-8">

          {/* Query Console */}
          <section className="bg-[#0b0e14] border border-zinc-800/80 rounded-2xl p-6 md:p-8 max-w-5xl mx-auto shadow-xl relative overflow-hidden">
            <div className="absolute top-0 right-0 w-80 h-80 bg-indigo-500/5 rounded-full blur-3xl -z-10" />
            <h2 className="text-xl font-semibold mb-2 flex items-center gap-2">
              <Search className="h-5 w-5 text-indigo-400" />
              <span>Research Console</span>
            </h2>
            <p className="text-sm text-zinc-400 mb-6">
              Enter your query. The multi-agent orchestrator will plan, search, verify, and compile a detailed report.
            </p>
            <form onSubmit={handleStartResearch} className="flex flex-col sm:flex-row gap-4">
              <input
                type="text" value={query} onChange={e => setQuery(e.target.value)}
                placeholder="e.g., Research latest AI coding assistants 2026..."
                className="flex-1 bg-[#111622] border border-zinc-800 rounded-xl px-4 py-3.5 text-zinc-200 placeholder-zinc-500 focus:outline-none focus:border-indigo-500 transition-colors"
                disabled={isRunning} required
              />
              <button type="submit" disabled={isRunning || !query.trim()}
                className="bg-indigo-600 hover:bg-indigo-500 disabled:bg-zinc-800 disabled:text-zinc-500 text-white font-medium rounded-xl px-6 py-3.5 flex items-center justify-center gap-2 transition-all shadow-lg cursor-pointer shrink-0">
                {isRunning ? (
                  <><Loader2 className="h-5 w-5 animate-spin" /><span>Researching...</span></>
                ) : (
                  <><Play className="h-5 w-5" /><span>Launch Agents</span></>
                )}
              </button>
            </form>
          </section>

          {/* Pipeline Visualization */}
          <section className="max-w-5xl mx-auto space-y-4">
            <h3 className="text-sm font-semibold text-zinc-400 tracking-wider uppercase pl-1">
              Active Agent Pipeline Visualization
            </h3>
            <div className="bg-[#0b0e14] border border-zinc-800/80 rounded-2xl p-6 md:p-8 shadow-xl">
              <div className="grid grid-cols-1 md:grid-cols-5 gap-6 items-center">

                {/* Planner */}
                <div className={`p-4 border-2 rounded-xl transition-all duration-300 flex flex-col items-center text-center ${getNodeColor(nodes.planner)}`}>
                  <BookOpen className="h-6 w-6 mb-2" />
                  <span className="text-sm font-bold">Planner</span>
                  <span className="text-[10px] text-zinc-400 mt-1">Decompose Tasks</span>
                </div>

                <div className="hidden md:flex justify-center">
                  <ChevronRight className="h-8 w-8 animate-pulse text-indigo-500/40" />
                </div>

                {/* Parallel Agents */}
                <div className="flex flex-col gap-4 border border-zinc-800/50 bg-[#07090e]/50 p-4 rounded-2xl relative">
                  <div className="absolute -top-3 left-4 bg-[#0b0e14] px-2 text-[10px] text-indigo-400 font-bold border border-indigo-500/20 rounded">
                    Parallel Execution
                  </div>
                  <div className={`p-3 border rounded-xl flex items-center gap-3 ${getNodeColor(nodes.search)}`}>
                    <Search className="h-4 w-4 shrink-0" />
                    <div className="text-left"><p className="text-xs font-bold">Web Search</p><p className="text-[9px] text-zinc-500">Tavily Engine</p></div>
                  </div>
                  <div className={`p-3 border rounded-xl flex items-center gap-3 ${getNodeColor(nodes.academic)}`}>
                    <Quote className="h-4 w-4 shrink-0" />
                    <div className="text-left"><p className="text-xs font-bold">Academic</p><p className="text-[9px] text-zinc-500">arXiv / Scholar</p></div>
                  </div>
                  <div className={`p-3 border rounded-xl flex items-center gap-3 ${getNodeColor(nodes.github)}`}>
                    <GitBranch className="h-4 w-4 shrink-0" />
                    <div className="text-left"><p className="text-xs font-bold">GitHub Code</p><p className="text-[9px] text-zinc-500">REST API Engine</p></div>
                  </div>
                </div>

                <div className="hidden md:flex justify-center">
                  <ChevronRight className="h-8 w-8 animate-pulse text-indigo-500/40" />
                </div>

                {/* Verify */}
                <div className={`p-4 border-2 rounded-xl flex flex-col items-center justify-center text-center transition-all duration-300 ${getNodeColor(nodes.verify)}`}>
                  <Shield className="h-5 w-5 mb-1" />
                  <span className="text-xs font-bold">Verify</span>
                  {confidence !== null && (
                    <span className={`text-[10px] font-bold mt-1.5 px-2 py-0.5 rounded border ${confidenceBadge(confidence)}`}>
                      {confidence.toFixed(0)}%
                    </span>
                  )}
                </div>
              </div>

              {/* Second row */}
              <div className="grid grid-cols-2 sm:grid-cols-5 gap-4 mt-6 pt-6 border-t border-zinc-800/40">
                {[
                  { node: "memory",   icon: <Database className="h-4 w-4 shrink-0" />,   label: "Memory Context" },
                  { node: "summarize",icon: <Sparkles className="h-4 w-4 shrink-0" />,   label: "Summarizer" },
                  { node: "citation", icon: <Quote className="h-4 w-4 shrink-0" />,       label: "Citations" },
                  { node: "report",   icon: <FileText className="h-4 w-4 shrink-0" />,    label: "Report Compile" },
                ].map(({ node, icon, label }) => (
                  <div key={node} className={`p-3 border rounded-xl flex items-center gap-2 justify-center ${getNodeColor(nodes[node])}`}>
                    {icon}
                    <span className="text-xs font-bold">{label}</span>
                  </div>
                ))}
                <div className={`p-3 border rounded-xl flex items-center gap-2 justify-center ${report ? "border-emerald-500 text-emerald-400 bg-emerald-500/10" : "border-zinc-800 text-zinc-500 bg-zinc-900/50"}`}>
                  <CheckCircle2 className="h-4 w-4 shrink-0" />
                  <span className="text-xs font-bold">Output Ready</span>
                </div>
              </div>
            </div>
          </section>

          {/* Terminal Log */}
          <section className="max-w-5xl mx-auto space-y-4">
            <h3 className="text-sm font-semibold text-zinc-400 tracking-wider uppercase pl-1 flex items-center gap-2">
              <Terminal className="h-4 w-4 text-indigo-400" />
              <span>Real-Time Pipeline Execution Log</span>
            </h3>
            <div className="bg-[#020408] border border-zinc-800/80 rounded-2xl p-5 shadow-2xl font-mono text-xs text-zinc-300">
              <div className="h-44 overflow-y-auto space-y-2 pr-2">
                {logs.length === 0 && (
                  <p className="text-zinc-600 italic">Terminal awaiting pipeline launch...</p>
                )}
                {logs.map((log, idx) => (
                  <div key={idx} className={`flex gap-3 leading-relaxed items-start ${log.type === "error" ? "bg-rose-500/5 border border-rose-500/20 rounded-lg px-2 py-1" : ""}`}>
                    <span className="text-zinc-600 select-none shrink-0">[{log.time}]</span>
                    {log.type === "success" && <span className="text-emerald-400 shrink-0 font-bold">[✓ Done]</span>}
                    {log.type === "error"   && <span className="text-rose-400 shrink-0 font-bold">[✗ Error]</span>}
                    {log.type === "system"  && <span className="text-indigo-400 shrink-0 font-bold">[System]</span>}
                    {log.type === "info"    && <span className="text-zinc-500 shrink-0 font-bold">[Agent]</span>}
                    <span className="text-zinc-300 flex-1">{log.text}</span>
                  </div>
                ))}
                <div ref={logEndRef} />
              </div>
            </div>
          </section>

          {/* Report Output */}
          {report && (
            <section className="max-w-5xl mx-auto bg-[#0b0e14] border border-zinc-800/80 rounded-2xl shadow-2xl overflow-hidden">

              {/* Report Header */}
              <div className="px-6 py-4 border-b border-zinc-800/80 bg-[#111622]">
                <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
                  <div>
                    <h3 className="text-lg font-bold text-white flex items-center gap-2">
                      <FileText className="h-5 w-5 text-indigo-400" />
                      Research Dossier Generated
                    </h3>
                    <div className="flex items-center gap-3 mt-1.5">
                      <p className="text-xs text-zinc-400">Compiled in three exportable formats.</p>
                      {report.confidence !== null && report.confidence !== undefined && (
                        <span className={`text-[11px] font-bold px-2.5 py-0.5 rounded-full border ${confidenceBadge(report.confidence)}`}>
                          Confidence: {report.confidence.toFixed(0)}%
                        </span>
                      )}
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    {[
                      { label: "MD",   path: report.reportPath, color: "text-indigo-400" },
                      { label: "PDF",  path: report.pdfPath,    color: "text-emerald-400" },
                      { label: "DOCX", path: report.docxPath,   color: "text-blue-400" },
                    ].map(({ label, path, color }) => (
                      <button key={label} onClick={() => handleDownload(path)}
                        className="bg-[#1a2030] hover:bg-[#252d43] border border-zinc-700/60 rounded-xl px-4 py-2 text-xs font-semibold flex items-center gap-1.5 cursor-pointer text-zinc-200 transition-colors">
                        <Download className={`h-3.5 w-3.5 ${color}`} />
                        {label}
                      </button>
                    ))}
                  </div>
                </div>
              </div>

              {/* Tabs */}
              <div className="flex border-b border-zinc-800/80 bg-[#0b0e14] px-4 overflow-x-auto">
                {TABS.map(tab => (
                  <button key={tab.id} onClick={() => setActiveTab(tab.id)}
                    className={`px-4 py-3.5 text-sm font-semibold border-b-2 transition-all cursor-pointer whitespace-nowrap ${activeTab === tab.id ? "border-indigo-500 text-indigo-400" : "border-transparent text-zinc-400 hover:text-zinc-200"}`}>
                    {tab.label}
                  </button>
                ))}
              </div>

              {/* Tab Content */}
              <div className="p-6 md:p-8 max-h-[600px] overflow-y-auto">

                {/* Executive Summary */}
                {activeTab === "summary" && (
                  <div>
                    <h4 className="text-lg font-bold text-white mb-4">Executive Summary &amp; Findings</h4>
                    <div className="bg-[#07090e] p-5 rounded-xl border border-zinc-800/60">
                      <MarkdownRenderer content={report.summary || "Summary not yet available."} />
                    </div>
                  </div>
                )}

                {/* Web Sources */}
                {activeTab === "web" && (
                  <div>
                    <h4 className="text-lg font-bold text-white mb-4">Web Search Results</h4>
                    {report.webResults && report.webResults.length > 0 ? (
                      <div className="space-y-4">
                        {report.webResults.map((r, idx) => (
                          <div key={idx} className="p-5 bg-[#07090e] rounded-xl border border-zinc-800/60 space-y-2">
                            <h5 className="font-semibold text-white text-sm">{r.title}</h5>
                            <p className="text-xs text-zinc-400 leading-relaxed">{r.snippet}</p>
                            <a href={r.url} target="_blank" rel="noreferrer"
                              className="text-xs text-indigo-400 hover:text-indigo-300 inline-flex items-center gap-1 mt-1">
                              <Globe className="h-3 w-3" />
                              <span className="truncate max-w-sm">{r.url}</span>
                              <ArrowUpRight className="h-3 w-3 shrink-0" />
                            </a>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <p className="text-zinc-500 text-sm">No web sources retrieved. Check your Tavily API key in <code className="text-zinc-400 bg-zinc-800/60 px-1 rounded">.env</code>.</p>
                    )}
                  </div>
                )}

                {/* Academic Papers */}
                {activeTab === "papers" && (
                  <div>
                    <h4 className="text-lg font-bold text-white mb-4">Retrieved Scholarly Research Papers</h4>
                    {report.papers && report.papers.length > 0 ? (
                      <div className="space-y-4">
                        {report.papers.map((p, idx) => (
                          <div key={idx} className="p-5 bg-[#07090e] rounded-xl border border-zinc-800/60 space-y-2">
                            <h5 className="font-semibold text-white text-base">{p.title}</h5>
                            <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-indigo-400">
                              <span>Authors: {p.authors?.join(", ") || "n.a."}</span>
                              <span>Year: {p.year || "n.d."}</span>
                              {p.doi && <span>DOI: {p.doi}</span>}
                            </div>
                            <p className="text-xs text-zinc-400 leading-relaxed">{p.snippet}</p>
                            <a href={p.url} target="_blank" rel="noreferrer"
                              className="text-xs text-indigo-400 hover:text-indigo-300 inline-flex items-center gap-1 mt-1">
                              Open Paper <ArrowUpRight className="h-3 w-3" />
                            </a>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <p className="text-zinc-500 text-sm">No academic papers found.</p>
                    )}
                  </div>
                )}

                {/* GitHub Repos */}
                {activeTab === "repos" && (
                  <div>
                    <h4 className="text-lg font-bold text-white mb-4">Related Codebases &amp; Open Source Projects</h4>
                    {report.repos && report.repos.length > 0 ? (
                      <div className="space-y-4">
                        {report.repos.map((repo, idx) => (
                          <div key={idx} className="p-5 bg-[#07090e] rounded-xl border border-zinc-800/60 space-y-2">
                            <div className="flex justify-between items-start gap-4">
                              <h5 className="font-semibold text-white text-base">{repo.title}</h5>
                              {repo.stars !== undefined && (
                                <span className="text-xs bg-amber-500/10 text-amber-400 px-2 py-0.5 rounded border border-amber-500/20 font-bold shrink-0">
                                  ★ {repo.stars.toLocaleString()}
                                </span>
                              )}
                            </div>
                            <div className="flex gap-4 text-xs text-indigo-400">
                              <span>Language: {repo.language || "N/A"}</span>
                              <span>License: {repo.license || "None"}</span>
                            </div>
                            <p className="text-xs text-zinc-400 leading-relaxed">{repo.snippet}</p>
                            <a href={repo.url} target="_blank" rel="noreferrer"
                              className="text-xs text-indigo-400 hover:text-indigo-300 inline-flex items-center gap-1 mt-1">
                              Browse Repository <ArrowUpRight className="h-3 w-3" />
                            </a>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <p className="text-zinc-500 text-sm">No GitHub repositories found.</p>
                    )}
                  </div>
                )}

                {/* Citations */}
                {activeTab === "citations" && (
                  <div>
                    <h4 className="text-lg font-bold text-white mb-4">Auto-Formatted Citation References</h4>
                    {report.citations && report.citations.length > 0 ? (
                      <div className="space-y-4">
                        {report.citations.map((cite, idx) => (
                          <div key={idx} className="p-5 bg-[#07090e] rounded-xl border border-zinc-800/60 space-y-3">
                            <h5 className="font-semibold text-white text-sm border-b border-zinc-800/50 pb-2">{cite.title}</h5>
                            <div className="space-y-2 text-xs">
                              {[["APA", cite.apa], ["IEEE", cite.ieee], ["MLA", cite.mla]].map(([fmt, val]) => (
                                <div key={fmt}>
                                  <span className="text-zinc-500 font-bold uppercase mr-2">{fmt}:</span>
                                  <span className="text-zinc-300 select-all">{val}</span>
                                </div>
                              ))}
                            </div>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <p className="text-zinc-500 text-sm">No citation indices found.</p>
                    )}
                  </div>
                )}

                {/* Full Report — Rendered Markdown */}
                {activeTab === "full" && (
                  <div>
                    <div className="flex items-center justify-between mb-4">
                      <h4 className="text-lg font-bold text-white">Full Research Report</h4>
                      <span className="text-xs text-zinc-500 bg-zinc-800/60 px-2 py-1 rounded">Rendered Markdown</span>
                    </div>
                    <div className="bg-[#07090e] p-5 rounded-xl border border-zinc-800/60">
                      <MarkdownRenderer content={report.markdown} />
                    </div>
                  </div>
                )}

              </div>
            </section>
          )}

        </main>
      </div>
    </div>
  );
}

