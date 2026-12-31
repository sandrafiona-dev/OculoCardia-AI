import React, { useState } from 'react';
import { motion } from 'framer-motion';
import { useNavigate } from 'react-router-dom';
import { jsPDF } from 'jspdf';
import {
    Upload,
    Activity,
    Heart,
    ChevronRight,
    ShieldCheck,
    Zap,
    BarChart3,
    Info,
    Clock,
    ScanHeart,
    Droplets,
    Share2,
    Printer,
    AlertTriangle,
    TrendingUp,
    Calendar,
    FileDown
} from 'lucide-react';
import ChatWidget from '../components/ChatWidget';

function Dashboard() {
    const navigate = useNavigate();
    const [file, setFile] = useState(null);
    const [imagePreview, setImagePreview] = useState(null);
    const [loading, setLoading] = useState(false);
    const [prediction, setPrediction] = useState(null);
    const [visuals, setVisuals] = useState(null);
    const [error, setError] = useState('');
    const [dragActive, setDragActive] = useState(false);

    const handleFile = (selectedFile) => {
        if (selectedFile && selectedFile.type.startsWith('image/')) {
            setFile(selectedFile);
            setImagePreview(URL.createObjectURL(selectedFile));
            setPrediction(null);
            setVisuals(null);
            setError('');
        }
    };

    const onDrag = (e) => {
        e.preventDefault();
        e.stopPropagation();
        if (e.type === "dragenter" || e.type === "dragover") {
            setDragActive(true);
        } else if (e.type === "dragleave") {
            setDragActive(false);
        }
    };

    const onDrop = (e) => {
        e.preventDefault();
        e.stopPropagation();
        setDragActive(false);
        if (e.dataTransfer.files && e.dataTransfer.files[0]) {
            handleFile(e.dataTransfer.files[0]);
        }
    };

    const generatePDF = () => {
        if (!prediction) return;

        const doc = new jsPDF();
        doc.setFont("helvetica", "bold");
        doc.setFontSize(22);
        doc.setTextColor(0, 0, 0);
        doc.text("OculoCardia AI - Screening Report", 20, 20);

        doc.setFontSize(12);
        doc.setFont("helvetica", "normal");
        doc.text(`Date: ${new Date().toLocaleString()}`, 20, 30);
        doc.line(20, 35, 190, 35);

        doc.setFont("helvetica", "bold");
        doc.text("Diabetic Retinopathy Risk Score:", 20, 50);
        doc.setFontSize(30);
        doc.setTextColor(prediction.riskScore > 30 ? 255 : 0, prediction.riskScore > 30 ? 0 : 200, 0);
        doc.text(`${prediction.riskScore}%`, 20, 65);

        doc.setFontSize(14);
        doc.setTextColor(0, 0, 0);
        doc.text("Analysis Details:", 20, 85);
        doc.setFontSize(11);
        doc.setFont("helvetica", "normal");
        doc.text(`• AI Model Score: ${prediction.modelScore}%`, 25, 95);
        doc.text(`• Vascular Fractal Dimension: ${prediction.fractalDimension}`, 25, 105);
        doc.text(`• Retinopathy Risk Level: ${prediction.riskLevel}`, 25, 115);

        doc.setFont("helvetica", "bold");
        doc.text("AI Insights:", 20, 130);
        doc.setFont("helvetica", "normal");
        const splitText = doc.splitTextToSize(prediction.insights, 170);
        doc.text(splitText, 20, 140);

        doc.setFontSize(10);
        doc.setTextColor(100, 100, 100);
        doc.text("Medical Disclaimer: This is a research prototype. It does not diagnose disease or measure", 20, 275);
        doc.text("heart health, and it does not replace an eye examination.", 20, 280);
        doc.text("This is an AI-generated report. Please consult an eye specialist for medical advice.", 20, 285);

        doc.save(`OculoCardia_Report_${Date.now()}.pdf`);
    };

    const handleUpload = async () => {
        if (!file) return;

        setLoading(true);
        setError('');
        setPrediction(null);
        setVisuals(null);
        const formData = new FormData();
        formData.append('file', file);

        try {
            const response = await fetch('http://localhost:8000/predict', {
                method: 'POST',
                body: formData,
            });
            const data = await response.json();
            // The backend reports failures as { status: 'error' } with HTTP 200
            if (!response.ok || data.status !== 'success' || !data.prediction) {
                console.error('Prediction failed:', data);
                setError('The analysis could not be completed. Check that the file is a clear retinal image and try again.');
                return;
            }
            setPrediction(data.prediction);
            setVisuals(data.visuals);
        } catch (err) {
            console.error('Error:', err);
            setError('Cannot reach the analysis server. Make sure the backend is running and try again.');
        } finally {
            setLoading(false);
        }
    };

    return (
        <motion.div
            initial={{ opacity: 0, x: 20 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, x: -20 }}
        >
            <div className="app-header" style={{ marginBottom: '2rem', borderBottom: 'none' }}>
                <div>
                    <h2 className="gradient-text font-heading" style={{ fontSize: '2rem' }}>Screening Dashboard</h2>
                    <p style={{ color: 'var(--text-dim)', fontSize: '0.85rem' }}>Research prototype | Estimates signs of diabetic retinopathy, not a diagnosis</p>
                </div>

                <div className="glass-panel" style={{ padding: '0.5rem 1.25rem', display: 'flex', alignItems: 'center', gap: '0.75rem', borderRadius: '100px' }}>
                    <div style={{ width: 8, height: 8, background: 'var(--success)', borderRadius: '50%', boxShadow: '0 0 10px var(--success)' }}></div>
                    <span style={{ fontSize: '0.85rem', fontWeight: 600 }}>Engine Active</span>
                </div>
            </div>

            <main className="dashboard-layout">
                <aside className="upload-card glass-panel" style={{ height: 'fit-content' }}>
                    <div style={{ marginBottom: '0.5rem' }}>
                        <h3 style={{ fontSize: '1.25rem', display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                            <Zap size={18} color="var(--accent-primary)" />
                            Scan Initialization
                        </h3>
                    </div>

                    <div
                        className={`dropzone-refined ${file ? 'has-file' : ''} ${dragActive ? 'active' : ''}`}
                        onDragEnter={onDrag}
                        onDragLeave={onDrag}
                        onDragOver={onDrag}
                        onDrop={onDrop}
                        onClick={() => document.getElementById('fileInput').click()}
                    >
                        {imagePreview ? (
                            <div className="preview-container">
                                <img src={imagePreview} alt="Retina Scan" />
                                <div style={{ padding: '1rem', background: 'rgba(0,0,0,0.4)', backdropFilter: 'blur(5px)', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                                    <span style={{ fontSize: '0.85rem', color: 'white' }}>{file.name}</span>
                                </div>
                            </div>
                        ) : (
                            <div style={{ animation: 'float 3s ease-in-out infinite' }}>
                                <div style={{ width: 80, height: 80, background: 'rgba(0, 242, 254, 0.05)', borderRadius: '50%', display: 'flex', alignItems: 'center', justifyContent: 'center', margin: '0 auto 1rem' }}>
                                    <Upload size={32} color="var(--accent-primary)" />
                                </div>
                                <p style={{ fontWeight: 600 }}>Drop Retina Image</p>
                            </div>
                        )}
                        <input type="file" id="fileInput" hidden onChange={(e) => handleFile(e.target.files[0])} accept="image/*" />
                    </div>

                    <button className="btn-action" onClick={handleUpload} disabled={!file || loading}>
                        {loading ? <span>Processing...</span> : <span>Initialize AI Analysis</span>}
                    </button>
                </aside>

                <div className="dashboard-content" style={{ display: 'flex', flexDirection: 'column', gap: '2rem' }}>
                    {/* 1. Analysis Pipeline (Visuals) on TOP */}
                    {visuals && (
                        <motion.div
                            initial={{ opacity: 0, y: -20 }}
                            animate={{ opacity: 1, y: 0 }}
                            className="visuals-container glass-panel"
                            style={{ padding: '2rem' }}
                        >
                            <div className="section-header" style={{ marginBottom: '1.5rem' }}>
                                <h3 style={{ fontSize: '1.25rem', display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                                    <ScanHeart size={20} color="var(--accent-primary)" />
                                    AI Computer Vision Pipeline
                                </h3>
                            </div>
                            <div className="visual-pipeline-grid" style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '1.5rem' }}>
                                <div className="visual-step">
                                    <p className="step-label" style={{ fontSize: '0.7rem', color: 'var(--accent-primary)', marginBottom: '0.75rem', fontWeight: 600 }}>I. GREEN CHANNEL</p>
                                    <div className="img-frame" style={{ borderRadius: '12px', overflow: 'hidden', border: '1px solid var(--glass-border)' }}>
                                        <img src={visuals.green} style={{ width: '100%', display: 'block' }} alt="Green Channel" />
                                    </div>
                                </div>
                                <div className="visual-step">
                                    <p className="step-label" style={{ fontSize: '0.7rem', color: 'var(--accent-primary)', marginBottom: '0.75rem', fontWeight: 600 }}>II. VESSEL THRESHOLD MAP</p>
                                    <div className="img-frame" style={{ borderRadius: '12px', overflow: 'hidden', border: '1px solid var(--glass-border)', background: '#000' }}>
                                        <img src={visuals.segmentation} style={{ width: '100%', display: 'block', filter: 'invert(1)' }} alt="Vessel threshold map" />
                                    </div>
                                </div>
                                <div className="visual-step">
                                    <p className="step-label" style={{ fontSize: '0.7rem', color: 'var(--accent-primary)', marginBottom: '0.75rem', fontWeight: 600 }}>III. GRAD-CAM HEATMAP</p>
                                    <div className="img-frame" style={{ borderRadius: '12px', overflow: 'hidden', border: '1px solid var(--glass-border)' }}>
                                        <img src={visuals.heatmap} style={{ width: '100%', display: 'block' }} alt="Heatmap" />
                                    </div>
                                </div>
                            </div>
                        </motion.div>
                    )}

                    {/* 2. Analysis Results BELOW */}
                    <section className="results-card glass-panel" style={{ width: '100%' }}>
                        <div className="results-header">
                            <h2 style={{ fontSize: '1.25rem' }}>Analysis Results</h2>
                        </div>

                        <div className="results-body">
                            {error && !loading && (
                                <div className="empty-state" role="alert">
                                    <AlertTriangle size={32} color="var(--danger)" style={{ marginBottom: '1rem' }} />
                                    <h3>Analysis Failed</h3>
                                    <p style={{ color: 'var(--text-dim)', fontSize: '0.9rem', marginTop: '0.5rem', maxWidth: '340px' }}>
                                        {error} No result was generated.
                                    </p>
                                </div>
                            )}

                            {!prediction && !loading && !error && (
                                <div className="empty-state">
                                    <Activity size={32} color="var(--text-dim)" style={{ marginBottom: '1rem' }} />
                                    <h3>Awaiting Scan Initialization</h3>
                                    <p style={{ color: 'var(--text-dim)', fontSize: '0.9rem', marginTop: '0.5rem', maxWidth: '300px' }}>
                                        Upload a fundus image to estimate signs of diabetic retinopathy.
                                    </p>
                                </div>
                            )}

                            {loading && (
                                <div className="empty-state">
                                    <div className="loading-orbit">
                                        <div className="orbit-circle"></div>
                                        <ScanHeart size={32} color="var(--accent-primary)" />
                                    </div>
                                    <p style={{ marginTop: '1.5rem', color: 'var(--accent-primary)', fontWeight: 600 }}>Analyzing image...</p>
                                </div>
                            )}

                            {prediction && (
                                <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
                                    <div className="results-top-strip" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '2.5rem' }}>
                                        <div className="risk-score-display">
                                            <span className={`risk-badge ${prediction.riskLevel === 'Low' ? 'badge-low' :
                                                prediction.riskLevel === 'Medium' ? 'badge-mod' : 'badge-high'
                                                }`}>
                                                {prediction.riskLevel.toUpperCase()} RISK
                                            </span>
                                            <h2 className="risk-title font-heading" style={{ fontSize: '4rem', margin: '0.5rem 0' }}>{(prediction.riskScore).toFixed(1)}%</h2>
                                            <p className="risk-desc">Diabetic Retinopathy Risk Score</p>
                                        </div>
                                        <div style={{ textAlign: 'right' }}>
                                            <Heart color="var(--accent-primary)" size={64} style={{ animation: 'pulse-glow 2s infinite' }} />
                                            <p style={{ fontSize: '0.7rem', color: 'var(--text-dim)', marginTop: '0.5rem' }}>Experimental thresholds</p>
                                        </div>
                                    </div>

                                    <div className="metrics-grid" style={{ marginBottom: '2.5rem' }}>
                                        <div className="metric-item">
                                            <div className="metric-value accent-text">{prediction.modelScore.toFixed(1)}%</div>
                                            <div className="metric-name">AI Model Score</div>
                                        </div>
                                        <div className="metric-item">
                                            <div className="metric-value accent-text">{(prediction.fractalDimension).toFixed(3)}</div>
                                            <div className="metric-name">Fractal Dimension</div>
                                        </div>
                                        <div className="metric-item">
                                            <div className="metric-value accent-text">{prediction.riskLevel}</div>
                                            <div className="metric-name">Retinopathy Risk</div>
                                        </div>
                                    </div>

                                    <div className="clinical-insights-box" style={{ padding: '1.5rem', background: 'rgba(255,255,255,0.03)', borderRadius: '16px', borderLeft: '4px solid var(--accent-primary)', marginBottom: '1rem' }}>
                                        <h4 style={{ fontSize: '0.8rem', color: 'var(--accent-primary)', textTransform: 'uppercase', marginBottom: '0.75rem', letterSpacing: '1px' }}>AI Insights</h4>
                                        <p style={{ fontSize: '1rem', color: 'var(--text-vibrant)', lineHeight: '1.6', letterSpacing: '0.2px' }}>{prediction.insights}</p>
                                    </div>

                                    <div style={{ padding: '1rem', background: 'rgba(255,255,255,0.02)', borderRadius: '12px', fontSize: '0.75rem', color: 'var(--text-dim)', marginBottom: '1.5rem', border: '1px solid var(--glass-border)' }}>
                                        <p style={{ marginBottom: '0.5rem' }}>
                                            <strong>How the score works:</strong> The score is 85% the AI model's prediction and 15% vessel complexity (fractal dimension). These weights are experimental and not clinically validated.
                                        </p>
                                        <p>
                                            <strong>What this is not:</strong> This score does not measure heart health or blood pressure, and it does not replace an eye examination.
                                        </p>
                                    </div>

                                    <div style={{ display: 'flex', gap: '1rem', justifyContent: 'center', marginBottom: '1rem' }}>
                                        <button className="btn-action" onClick={generatePDF} disabled={!prediction} style={{ flex: 1, maxWidth: '300px' }}>
                                            <FileDown size={20} />
                                            Export Results
                                        </button>
                                        
                                        {prediction.prevention && (
                                            <button 
                                                className="btn-action" 
                                                onClick={() => navigate('/prevention', { state: { prevention: prediction.prevention, riskLevel: prediction.riskLevel } })}
                                                style={{ flex: 1, maxWidth: '300px', background: 'transparent', border: '1px solid var(--accent-primary)', color: 'var(--accent-primary)' }}
                                            >
                                                <ShieldCheck size={20} />
                                                View Prevention Roadmap
                                            </button>
                                        )}
                                    </div>
                                </motion.div>
                            )}
                        </div>
                    </section>
                </div>
            </main>
            
            {/* Clinical AI Chatbot */}
            <ChatWidget context={prediction} />
        </motion.div>
    );
}

export default Dashboard;
