import { useState, useRef, useEffect } from 'react'
import api from '../lib/api'

export default function LiveAssistant({ user }) {
    return (
        <div className="flex flex-col h-full bg-slate-900 border-l border-slate-800">
            {/* Header */}
            <div className="px-6 py-4 border-b border-slate-800 flex items-center justify-between shrink-0 bg-slate-900/95 backdrop-blur z-10 sticky top-0 shadow-sm">
                <div className="flex items-center gap-3">
                    <div className="w-2.5 h-2.5 rounded-full shadow-[0_0_8px_rgba(20,184,166,0.6)] shrink-0 bg-teal-500 animate-pulse" />
                    <div className="font-semibold text-[15px] text-white">
                        Background Recording Active
                    </div>
                </div>
            </div>

            <div className="flex-1 flex flex-col items-center justify-center p-8 text-center animate-fade-in">
                <div className="w-16 h-16 rounded-2xl bg-indigo-500/10 flex items-center justify-center text-3xl mb-6 shadow-inner border border-indigo-500/20">
                    🎙️
                </div>
                <h2 className="text-xl font-bold text-white mb-2">MeetMind Live is now an Extension Plugin!</h2>
                <div className="text-slate-400 text-sm max-w-lg mt-4 space-y-4">
                    <p className="bg-slate-800/50 p-4 border border-slate-700 rounded-xl text-left">
                        <strong className="text-indigo-400 block mb-1">1. Start Capture</strong>
                        Open the MeetMind Chrome Extension while in your Google Meet, and click <b>Start Capture</b>.
                    </p>
                    <p className="bg-slate-800/50 p-4 border border-slate-700 rounded-xl text-left">
                        <strong className="text-indigo-400 block mb-1">2. Background Recording</strong>
                        Your meeting audio (both your mic and other speakers) along with any shared slides are silently recorded in glorious HD locally on your browser.
                    </p>
                    <p className="bg-slate-800/50 p-4 border border-slate-700 rounded-xl text-left">
                        <strong className="text-green-400 block mb-1">3. Stop & Chat</strong>
                        When finished, click <b>Stop Capture</b> in the extension. The popup will say 'Processing...'. Wait ~10 seconds, and your browser will completely <b>auto-navigate</b> to the brand new AI Chat page covering everything discussed!
                    </p>
                </div>
            </div>
        </div>
    )
}
