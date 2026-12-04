// ===================================
// 1. IMPORT LIBRARIES
// ===================================

import { useState, useEffect, useRef } from "react";

import { recordUntilSilence } from "./audioRecorder.js";

import "./App.css";


// ===================================
// 2. DEFINE CONFIGURATION
// ===================================

const API_URL = "http://127.0.0.1:8000";

const GREETING =
    "Hello! I am your AI customer support assistant. " +
    "How can I help you today?";


// ===================================
// 3. DEFINE MAIN APPLICATION
// ===================================

function App() {

    // Customer text input.

    const [message, setMessage] = useState("");

    // Conversation history.

    const [messages, setMessages] = useState([
        {
            role: "agent",
            text: GREETING
        }
    ]);

    // Conversation information.

    const [sessionId, setSessionId] = useState(null);

    const [intent, setIntent] = useState("-");

    // Latency monitoring.

    const [latency, setLatency] = useState(0);

    const [sttLatency, setSttLatency] = useState(0);

    const [ttsLatency, setTtsLatency] = useState(0);

    // Application status.

    const [backendOnline, setBackendOnline] = useState(false);

    const [loading, setLoading] = useState(false);

    const [error, setError] = useState("");

    // Voice conversation status.

    const [callActive, setCallActive] = useState(false);

    const [voiceStatus, setVoiceStatus] = useState("Ready");

    const [voiceEnabled, setVoiceEnabled] = useState(true);

    // Call duration and microphone energy.

    const [callDuration, setCallDuration] = useState(0);

    const [audioEnergy, setAudioEnergy] = useState(0);


    // ===================================
    // 4. DEFINE REFERENCES
    // ===================================

    const messagesEndRef = useRef(null);

    const sessionRef = useRef(null);

    const streamRef = useRef(null);

    const controllerRef = useRef(null);

    const busyRef = useRef(false);

    const callStartRef = useRef(null);


    // ===================================
    // 5. CHECK BACKEND CONNECTION
    // ===================================

    useEffect(() => {

        async function checkBackend() {

            try {

                const response = await fetch(
                    `${API_URL}/health`,
                    {
                        signal: AbortSignal.timeout(4000)
                    }
                );

                setBackendOnline(response.ok);

            } catch {

                setBackendOnline(false);

            }

        }

        checkBackend();

        const interval = setInterval(
            checkBackend,
            5000
        );

        return () => clearInterval(interval);

    }, []);


    // ===================================
    // 6. AUTOMATIC CONVERSATION SCROLLING
    // ===================================

    useEffect(() => {

        const container =
            messagesEndRef.current?.parentElement;

        if (container) {

            container.scrollTo({
                top: container.scrollHeight,
                behavior: "smooth"
            });

        }

    }, [messages, loading]);


    // ===================================
    // 7. CALL DURATION MONITORING
    // ===================================

    useEffect(() => {

        if (!callActive) return;

        const interval = setInterval(() => {

            if (callStartRef.current !== null) {

                const elapsed = Math.floor(
                    (
                        performance.now() -
                        callStartRef.current
                    ) / 1000
                );

                setCallDuration(elapsed);

            }

        }, 1000);

        return () => clearInterval(interval);

    }, [callActive]);


    // ===================================
    // 8. CLEAN UP ON COMPONENT REMOVAL
    // ===================================

    useEffect(() => {

        return () => {

            controllerRef.current?.abort();

            streamRef.current?.getTracks().forEach(
                track => track.stop()
            );

        };

    }, []);


    // ===================================
    // 9. FORMAT CALL DURATION
    // ===================================

    function formatDuration(seconds) {

        const minutes = Math.floor(seconds / 60);

        const remainingSeconds = seconds % 60;

        return (
            String(minutes).padStart(2, "0") +
            ":" +
            String(remainingSeconds).padStart(2, "0")
        );

    }


    // ===================================
    // 10. CHECK API RESPONSE
    // ===================================

    async function checkResponse(response) {

        if (!response.ok) {

            const details = await response.text();

            throw new Error(
                `HTTP ${response.status}: ${details}`
            );

        }

    }


    // ===================================
    // 11. GENERATE AND PLAY AI SPEECH
    // ===================================

    async function speakResponse(text, signal) {

        signal?.throwIfAborted();

        setVoiceStatus("Generating speech...");

        const response = await fetch(
            `${API_URL}/synthesize`,
            {
                method: "POST",

                headers: {
                    "Content-Type": "application/json"
                },

                body: JSON.stringify({ text }),

                signal: signal
            }
        );

        await checkResponse(response);

        signal?.throwIfAborted();


        // -----------------------------------
        // READ TTS LATENCY
        // -----------------------------------

        const measuredLatency = Number(
            response.headers.get("X-TTS-Latency")
        );

        setTtsLatency(
            Number.isFinite(measuredLatency)
                ? measuredLatency
                : 0
        );


        // -----------------------------------
        // CONVERT RESPONSE INTO AUDIO
        // -----------------------------------

        const audioBlob = await response.blob();

        signal?.throwIfAborted();

        const audioUrl = URL.createObjectURL(audioBlob);

        const audio = new Audio(audioUrl);

        setVoiceStatus("Speaking...");

        let cancelPlayback;

        try {

            // Wait until the AI finishes speaking.

            await new Promise((resolve, reject) => {

                cancelPlayback = () => {

                    audio.pause();

                    reject(
                        new DOMException(
                            "Call ended",
                            "AbortError"
                        )
                    );

                };

                signal?.addEventListener(
                    "abort",
                    cancelPlayback,
                    { once: true }
                );

                audio.onended = resolve;

                audio.onerror = () => reject(
                    new Error("Audio playback failed")
                );

                if (signal?.aborted) {

                    cancelPlayback();

                    return;

                }

                audio.play().catch(reject);

            });

        } finally {

            signal?.removeEventListener(
                "abort",
                cancelPlayback
            );

            audio.pause();

            URL.revokeObjectURL(audioUrl);

        }

    }


    // ===================================
    // 12. PROCESS CUSTOMER MESSAGE
    // ===================================

    async function processMessage(
        customerMessage,
        source = "text",
        signal
    ) {

        signal?.throwIfAborted();

        if (!customerMessage.trim()) return;


        // -----------------------------------
        // ADD CUSTOMER MESSAGE TO TRANSCRIPT
        // -----------------------------------

        setMessages(previous => [
            ...previous,
            {
                role: "customer",
                text: customerMessage,
                source: source
            }
        ]);

        setVoiceStatus("Thinking...");


        // -----------------------------------
        // SEND MESSAGE TO FASTAPI
        // -----------------------------------

        const response = await fetch(
            `${API_URL}/chat`,
            {
                method: "POST",

                headers: {
                    "Content-Type": "application/json"
                },

                body: JSON.stringify({
                    message: customerMessage,
                    session_id: sessionRef.current
                }),

                signal: signal
            }
        );

        await checkResponse(response);

        const result = await response.json();

        signal?.throwIfAborted();


        // -----------------------------------
        // PRESERVE CONVERSATION MEMORY
        // -----------------------------------

        sessionRef.current = result.session_id;

        setSessionId(result.session_id);

        setIntent(result.intent);

        setLatency(result.latency);


        // -----------------------------------
        // DISPLAY AGENT RESPONSE
        // -----------------------------------

        setMessages(previous => [
            ...previous,
            {
                role: "agent",
                text: result.response
            }
        ]);


        // -----------------------------------
        // GENERATE AND PLAY AGENT SPEECH
        // -----------------------------------

        if (source === "voice" || voiceEnabled) {

            await speakResponse(
                result.response,
                signal
            );

        }


        // -----------------------------------
        // RETURN BACKEND RESULT
        // -----------------------------------

        // IMPORTANT:
        // Return the API response only after
        // the agent finishes speaking.

        // The voice loop will check the
        // end_call flag in this result.

        return result;

    }


    // ===================================
    // 13. TRANSCRIBE CUSTOMER AUDIO
    // ===================================

    async function transcribeRecording(
        audioBlob,
        signal
    ) {

        setVoiceStatus("Transcribing...");

        let extension = "webm";

        if (audioBlob.type.includes("mp4")) {

            extension = "mp4";

        } else if (audioBlob.type.includes("ogg")) {

            extension = "ogg";

        } else if (audioBlob.type.includes("wav")) {

            extension = "wav";

        }


        // Prepare multipart audio upload.

        const formData = new FormData();

        formData.append(
            "file",
            audioBlob,
            `customer.${extension}`
        );


        // Send audio to FastAPI.

        const response = await fetch(
            `${API_URL}/transcribe`,
            {
                method: "POST",
                body: formData,
                signal: signal
            }
        );

        await checkResponse(response);

        const result = await response.json();

        signal?.throwIfAborted();

        setSttLatency(result.latency);

        return result.text;

    }


    // ===================================
    // 14. RESET CONVERSATION
    // ===================================

    function resetConversation() {

        sessionRef.current = null;

        setSessionId(null);

        setIntent("-");

        setLatency(0);

        setSttLatency(0);

        setTtsLatency(0);

        setCallDuration(0);

        setAudioEnergy(0);

        setMessage("");

        setError("");

        setMessages([
            {
                role: "agent",
                text: GREETING
            }
        ]);

    }


    // ===================================
    // 15. START AUTOMATIC VOICE CALL
    // ===================================

    async function startCall() {

        if (
            busyRef.current ||
            !backendOnline
        ) return;

        busyRef.current = true;

        resetConversation();

        setLoading(true);

        setCallActive(true);

        callStartRef.current = performance.now();


        // -----------------------------------
        // CREATE CALL CONTROLLER
        // -----------------------------------

        const controller = new AbortController();

        controllerRef.current = controller;

        const signal = controller.signal;

        let stream = null;

        try {

            // -----------------------------------
            // 15.1. REQUEST MICROPHONE ACCESS
            // -----------------------------------

            setVoiceStatus("Requesting microphone...");

            stream =
                await navigator.mediaDevices.getUserMedia({

                    audio: {

                        echoCancellation: true,

                        noiseSuppression: true,

                        autoGainControl: true

                    }

                });

            streamRef.current = stream;

            signal.throwIfAborted();


            // -----------------------------------
            // 15.2. SPEAK INITIAL GREETING
            // -----------------------------------

            // Disable microphone while AI speaks.

            stream.getAudioTracks().forEach(
                track => track.enabled = false
            );

            await speakResponse(
                GREETING,
                signal
            );


            // ===================================
            // 15.3. AUTOMATIC CONVERSATION LOOP
            // ===================================

            while (!signal.aborted) {

                // Enable microphone.

                stream.getAudioTracks().forEach(
                    track => track.enabled = true
                );

                setLoading(false);


                // -----------------------------------
                // RECORD CUSTOMER SPEECH
                // -----------------------------------

                const audioBlob =
                    await recordUntilSilence(
                        stream,
                        {
                            signal: signal,

                            onStatus: setVoiceStatus,

                            onEnergy: setAudioEnergy
                        }
                    );

                signal.throwIfAborted();


                // Continue listening if no speech.

                if (!audioBlob) continue;


                // -----------------------------------
                // DISABLE MICROPHONE
                // -----------------------------------

                stream.getAudioTracks().forEach(
                    track => track.enabled = false
                );

                setAudioEnergy(0);

                setLoading(true);


                // -----------------------------------
                // CONVERT SPEECH INTO TEXT
                // -----------------------------------

                const transcription =
                    await transcribeRecording(
                        audioBlob,
                        signal
                    );

                if (!transcription.trim()) continue;

                console.log(
                    "[CUSTOMER SPEECH]",
                    transcription
                );


                // -----------------------------------
                // PROCESS AND SPEAK AI RESPONSE
                // -----------------------------------

                const result = await processMessage(
                    transcription,
                    "voice",
                    signal
                );


                // ===================================
                // 15.4. AUTOMATIC CALL TERMINATION
                // ===================================

                // The backend determines whether
                // the customer wants to end the call.

                // processMessage waits until the
                // goodbye audio finishes playing.

                if (result?.end_call === true) {

                    console.log(
                        "[CALL] Automatic termination requested."
                    );

                    setVoiceStatus("Ending call...");

                    // Stop the conversation loop.

                    break;

                }


                // Briefly wait before listening again.

                await new Promise(
                    resolve => setTimeout(resolve, 250)
                );

            }

        } catch (error) {

            if (error.name !== "AbortError") {

                console.error("[CALL ERROR]", error);

                setError(error.message);

            }

        } finally {

            // ===================================
            // 15.5. RELEASE ALL CALL RESOURCES
            // ===================================

            // Cancel any remaining call operations.

            controller.abort();

            // Stop microphone recording.

            stream?.getTracks().forEach(
                track => track.stop()
            );

            streamRef.current = null;

            controllerRef.current = null;

            busyRef.current = false;


            // -----------------------------------
            // SAVE FINAL CALL DURATION
            // -----------------------------------

            if (callStartRef.current !== null) {

                setCallDuration(
                    Math.floor(
                        (
                            performance.now() -
                            callStartRef.current
                        ) / 1000
                    )
                );

            }


            // -----------------------------------
            // RESET CALL STATUS
            // -----------------------------------

            setCallActive(false);

            setLoading(false);

            setAudioEnergy(0);

            setVoiceStatus("Call ended");

            callStartRef.current = null;


            // -----------------------------------
            // CLEAR ACTIVE CONVERSATION SESSION
            // -----------------------------------

            // Prevent future messages from reusing
            // an already terminated call session.

            // Keep the displayed session ID and
            // transcript for reviewing the call.

            sessionRef.current = null;

            console.log("[CALL] Conversation ended");

        }

    }


    // ===================================
    // 16. MANUALLY END VOICE CALL
    // ===================================

    function endCall() {

        setVoiceStatus("Ending call...");


        // Cancel recording, requests and playback.

        controllerRef.current?.abort();


        // Release microphone immediately.

        streamRef.current?.getTracks().forEach(
            track => track.stop()
        );

        setAudioEnergy(0);

    }


    // ===================================
    // 17. HANDLE TEXT CONVERSATION
    // ===================================

    async function sendMessage(event) {

        event.preventDefault();

        const customerMessage = message.trim();

        if (
            !customerMessage ||
            busyRef.current ||
            callActive ||
            !backendOnline
        ) return;

        busyRef.current = true;

        setLoading(true);

        setMessage("");

        setError("");

        const controller = new AbortController();

        controllerRef.current = controller;

        let conversationEnded = false;

        try {

            const result = await processMessage(
                customerMessage,
                "text",
                controller.signal
            );


            // Handle termination in text chat.

            if (result?.end_call === true) {

                conversationEnded = true;

                sessionRef.current = null;

                console.log(
                    "[CHAT] Conversation ended."
                );

            }

        } catch (error) {

            if (error.name !== "AbortError") {

                setError(error.message);

            }

        } finally {

            controllerRef.current = null;

            busyRef.current = false;

            setLoading(false);

            setVoiceStatus(
                conversationEnded
                    ? "Conversation ended"
                    : "Ready"
            );

        }

    }


    // ===================================
    // 18. START NEW TEXT CONVERSATION
    // ===================================

    function newConversation() {

        if (busyRef.current) return;

        resetConversation();

        setVoiceStatus("Ready");

    }


    // ===================================
    // 19. BUILD USER INTERFACE
    // ===================================

    return (

        <div className="dashboard">


            {/* HEADER */}

            <header className="header">

                <div>

                    <h1>AI Business Calling Agent</h1>

                    <p>Intelligent Customer Support System</p>

                </div>

                <span className={
                    backendOnline
                        ? "status online"
                        : "status offline"
                }>

                    {backendOnline
                        ? "Backend Online"
                        : "Backend Offline"}

                </span>

            </header>


            {/* LATENCY MONITORING */}

            <section className="metrics">

                <div className="metric-card">

                    <p>STT Latency</p>

                    <h2>{sttLatency.toFixed(3)} s</h2>

                </div>

                <div className="metric-card">

                    <p>API Latency</p>

                    <h2>{latency.toFixed(3)} s</h2>

                </div>

                <div className="metric-card">

                    <p>TTS Latency</p>

                    <h2>{ttsLatency.toFixed(3)} s</h2>

                </div>

            </section>


            {/* AUTOMATIC VOICE CALL PANEL */}

            <section className="voice-panel">

                <div className={
                    callActive
                        ? "microphone-icon call-active"
                        : "microphone-icon"
                }>

                    <svg
                        width="38"
                        height="38"
                        viewBox="0 0 24 24"
                        fill="none"
                        stroke="currentColor"
                        strokeWidth="1.8"
                        strokeLinecap="round"
                        strokeLinejoin="round"
                        aria-hidden="true"
                    >

                        <rect
                            x="9"
                            y="2"
                            width="6"
                            height="13"
                            rx="3"
                        />

                        <path d="M5 10v2a7 7 0 0 0 14 0v-2" />

                        <path d="M12 19v3M8 22h8" />

                    </svg>

                </div>

                <h2>AI Customer Assistant</h2>


                {/* CALL DURATION */}

                <div className="call-duration">

                    {formatDuration(callDuration)}

                </div>


                {/* VOICE STATUS */}

                <p className="voice-status" role="status">

                    {voiceStatus}

                </p>


                {/* LIVE MICROPHONE ENERGY */}

                <div className="energy-meter">

                    <div
                        className="energy-fill"
                        style={{
                            width: `${
                                Math.min(audioEnergy * 1000, 100)
                            }%`
                        }}
                    />

                </div>


                {/* DETECTED CUSTOMER INTENT */}

                <p className="detected-intent">

                    Detected Intent:{" "}

                    {intent.replaceAll("_", " ")}

                </p>


                {/* START AND END CALL BUTTONS */}

                <div className="voice-controls">

                    <button

                        className="start-recording"

                        onClick={startCall}

                        disabled={
                            callActive ||
                            loading ||
                            !backendOnline
                        }

                    >

                        Start Call

                    </button>

                    <button

                        className="stop-recording"

                        onClick={endCall}

                        disabled={!callActive}

                    >

                        End Call

                    </button>

                </div>


                {/* SPOKEN TEXT RESPONSE OPTION */}

                <label className="voice-option">

                    <input

                        type="checkbox"

                        checked={voiceEnabled}

                        disabled={callActive || loading}

                        onChange={event =>
                            setVoiceEnabled(
                                event.target.checked
                            )
                        }

                    />

                    Enable spoken responses for text chat

                </label>

            </section>


            {/* CONVERSATION TRANSCRIPT */}

            <section className="chat-container">

                <div className="chat-header">

                    <h2>Live Conversation</h2>

                    <button

                        onClick={newConversation}

                        disabled={callActive || loading}

                    >

                        New Conversation

                    </button>

                </div>


                {/* DISPLAY CONVERSATION MESSAGES */}

                <div className="messages">

                    {messages.map((item, index) => (

                        <div

                            key={index}

                            className={`message ${item.role}`}

                        >

                            <span className="message-role">

                                {item.role === "agent"

                                    ? "AI Agent"

                                    : item.source === "voice"

                                        ? "Customer · Voice"

                                        : "Customer"}

                            </span>

                            <p>{item.text}</p>

                        </div>

                    ))}

                    {loading && (

                        <div className="message agent">

                            {voiceStatus}

                        </div>

                    )}

                    <div ref={messagesEndRef} />

                </div>


                {/* DISPLAY ERRORS */}

                {error && (

                    <p className="error" role="alert">

                        {error}

                    </p>

                )}


                {/* TEXT CONVERSATION INPUT */}

                <form

                    className="input-container"

                    onSubmit={sendMessage}

                >

                    <input

                        type="text"

                        placeholder="Enter your message..."

                        value={message}

                        onChange={event =>
                            setMessage(event.target.value)
                        }

                        disabled={callActive || loading}

                    />

                    <button

                        type="submit"

                        disabled={
                            callActive ||
                            loading ||
                            !backendOnline
                        }

                    >

                        Send

                    </button>

                </form>

            </section>


            {/* FOOTER */}

            <footer>

                Session: {sessionId || "Not started"}

                <p>

                    Qwen | LangGraph | FastAPI |
                    Whisper | Piper

                </p>

            </footer>

        </div>

    );

}


// ===================================
// 20. EXPORT APPLICATION
// ===================================

export default App;