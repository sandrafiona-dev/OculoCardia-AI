import React, { useState } from 'react';
import { motion } from 'framer-motion';
import { Brain, Cpu, Database, Eye, Activity, ShieldCheck } from 'lucide-react';

const About = () => {
    const [showModal, setShowModal] = useState(false);

    const features = [
        {
            icon: <Eye className="text-cyan-400" />,
            title: "Vascular Imaging",
            desc: "The retina is the only human organ where live blood vessels are directly visible."
        },
        {
            icon: <Brain className="text-blue-400" />,
            title: "Vessel Mapping",
            desc: "Contrast enhancement and thresholding give a rough map of the vessel tree."
        },
        {
            icon: <Cpu className="text-indigo-400" />,
            title: "Deep Inference",
            desc: "A fine-tuned ResNet-50 looks for signs of diabetic retinopathy, with Grad-CAM showing what influenced it."
        },
        {
            icon: <Activity className="text-emerald-400" />,
            title: "Vessel Complexity",
            desc: "Fractal Dimension (FD) estimates how complex the vessel tree is."
        }
    ];

    return (
        <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0 }}
            className="about-page"
        >
            <div className="glass-panel" style={{ padding: '3rem', marginBottom: '2rem' }}>
                <h2 className="gradient-text font-heading" style={{ fontSize: '2.5rem', marginBottom: '1.5rem' }}>The Science Behind The Vision</h2>
                <p style={{ color: 'var(--text-muted)', fontSize: '1.1rem', lineHeight: '1.8', maxWidth: '800px' }}>
                    The retina is the one place where blood vessels can be seen directly. OculoCardia AI looks for signs of
                    diabetic retinopathy, which research links to higher cardiovascular risk. It does not measure heart risk
                    itself. This is a research prototype, not a medical diagnosis.
                </p>

                <div className="metrics-grid" style={{ marginTop: '3rem' }}>
                    {features.map((f, i) => (
                        <div key={i} className="metric-item">
                            <div style={{ marginBottom: '1rem' }}>{f.icon}</div>
                            <h4 style={{ color: 'white', marginBottom: '0.5rem' }}>{f.title}</h4>
                            <p style={{ color: 'var(--text-dim)', fontSize: '0.9rem' }}>{f.desc}</p>
                        </div>
                    ))}
                </div>
            </div>

            <div className="dashboard-layout" style={{ gridTemplateColumns: '1fr 1fr' }}>
                <div className="glass-panel" style={{ padding: '2rem' }}>
                    <h3 className="font-heading" style={{ marginBottom: '1rem' }}>Model Pipeline</h3>
                    <div className="pipeline-step">
                        <div className="step-num">01</div>
                        <div>
                            <p className="step-title">Preprocessing</p>
                            <p className="step-desc">CLAHE enhancement & Green Channel extraction via OpenCV.</p>
                        </div>
                    </div>
                    <div className="pipeline-step">
                        <div className="step-num">02</div>
                        <div>
                            <p className="step-title">Segmentation</p>
                            <p className="step-desc">Otsu thresholding for an approximate vessel map.</p>
                        </div>
                    </div>
                    <div className="pipeline-step">
                        <div className="step-num">03</div>
                        <div>
                            <p className="step-title">Feature Extraction</p>
                            <p className="step-desc">Calculation of fractal complexity from the vessel map.</p>
                        </div>
                    </div>
                </div>

                <div className="glass-panel" style={{ padding: '2rem', display: 'flex', flexDirection: 'column', justifyContent: 'center', textAlign: 'center' }}>
                    <div className="logo-badge" style={{ margin: '0 auto 1.5rem', width: 60, height: 60 }}>
                        <Database size={30} />
                    </div>
                    <h3 className="font-heading">Data Sourcing</h3>
                    <p style={{ color: 'var(--text-muted)', marginTop: '1rem' }}>
                        Trained on graded retinal images from EyePACS, RetinaMNIST, IDRiD and RFMiD 2.0.
                    </p>
                    <button 
                        className="btn-action" 
                        onClick={() => setShowModal(true)}
                        style={{ marginTop: '2rem', background: 'transparent', border: '1px solid var(--accent-primary)', color: 'var(--accent-primary)' }}
                    >
                        Dataset Documentation
                    </button>
                </div>
            </div>

            {/* Dataset Documentation Modal */}
            {showModal && (
                <div className="modal-overlay" onClick={() => setShowModal(false)}>
                    <motion.div 
                        initial={{ scale: 0.9, opacity: 0 }}
                        animate={{ scale: 1, opacity: 1 }}
                        className="glass-panel modal-content"
                        onClick={e => e.stopPropagation()}
                        style={{ maxWidth: '600px', width: '90%', padding: '2.5rem', position: 'relative' }}
                    >
                        <button className="modal-close" onClick={() => setShowModal(false)}>×</button>
                        <h3 className="font-heading" style={{ color: 'var(--accent-primary)', marginBottom: '1.5rem', fontSize: '1.8rem' }}>Dataset Specifications</h3>
                        
                        <div style={{ textAlign: 'left', display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
                            <div className="dataset-source">
                                <h4 style={{ color: 'white', marginBottom: '0.5rem' }}>EyePACS (Kaggle)</h4>
                                <p style={{ color: 'var(--text-dim)', fontSize: '0.9rem' }}>1,000+ images graded for diabetic retinopathy from 0 (none) to 4 (most severe). The model learns to separate grade 0 from grades 1 to 4.</p>
                                <a href="https://www.kaggle.com/c/diabetic-retinopathy-detection" target="_blank" rel="noreferrer" style={{ color: 'var(--accent-primary)', fontSize: '0.8rem', textDecoration: 'none' }}>Official Page ↗</a>
                            </div>

                            <div className="dataset-source" style={{ background: 'rgba(255,255,255,0.03)', padding: '1rem', borderRadius: '12px' }}>
                                <h4 style={{ color: 'white', marginBottom: '0.5rem', fontSize: '0.9rem' }}>Validation Integrity</h4>
                                <p style={{ color: 'var(--text-dim)', fontSize: '0.8rem' }}>The model was then fine-tuned on RetinaMNIST, IDRiD and RFMiD 2.0 (all CC BY 4.0) with balanced classes, and tested on images it was not trained on.</p>
                            </div>
                        </div>
                    </motion.div>
                </div>
            )}

            <style dangerouslySetInnerHTML={{
                __html: `
        .pipeline-step {
          display: flex;
          gap: 1.5rem;
          margin-bottom: 1.5rem;
          padding: 1rem;
          background: rgba(255,255,255,0.02);
          border-radius: 12px;
        }
        .step-num {
          font-family: 'Outfit';
          font-size: 1.5rem;
          font-weight: 700;
          color: var(--accent-primary);
          opacity: 0.5;
        }
        .step-title { font-weight: 600; color: white; }
        .step-desc { color: var(--text-dim); font-size: 0.85rem; }

        .modal-overlay {
          position: fixed;
          top: 0;
          left: 0;
          width: 100%;
          height: 100%;
          background: rgba(0,0,0,0.8);
          backdrop-filter: blur(10px);
          display: flex;
          align-items: center;
          justify-content: center;
          z-index: 1000;
        }
        .modal-close {
          position: absolute;
          top: 1rem;
          right: 1.5rem;
          background: none;
          border: none;
          color: white;
          font-size: 2rem;
          cursor: pointer;
          opacity: 0.5;
          transition: 0.3s;
        }
        .modal-close:hover { opacity: 1; }
      `}} />
        </motion.div>
    );
};

export default About;
