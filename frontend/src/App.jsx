// ===================================
// 1. IMPORT LIBRARIES
// ===================================

import { useState, useEffect, useRef } from "react";

import { recordUntilSilence } from "./audioRecorder.js";

import "./App.css";
import TelephonyPanel from "./components/TelephonyPanel.jsx";

// ===================================
// 2. DEFINE CONFIGURATION
// ===================================

const API_URL = "http://127.0.0.1:8000";

const GREETING =
    "Hello! I am your AI customer support assistant. " +
    "How can I help you today?";

const DEFAULT_ANALYTICS = {

    total_sessions: 0,
    active_sessions: 0,
    ended_sessions: 0,
    total_turns: 0,

    average_latency: 0,
    minimum_latency: 0,
    maximum_latency: 0,

    average_session_duration: 0,

    intent_distribution: []

};


// ===================================
// 3. DEFINE MAIN APPLICATION
// ===================================

function App() {

    // -----------------------------------
    // CONVERSATION STATE
    // -----------------------------------

    const [message, setMessage] = useState("");

    const [messages, setMessages] = useState([
        {
            role: "agent",
            text: GREETING
        }
    ]);

    const [sessionId, setSessionId] = useState(null);

    const [intent, setIntent] = useState("-");


    // -----------------------------------
    // LATENCY MONITORING
    // -----------------------------------

    const [latency, setLatency] = useState(0);

    const [sttLatency, setSttLatency] = useState(0);

    const [ttsLatency, setTtsLatency] = useState(0);


    // -----------------------------------
    // APPLICATION STATUS
    // -----------------------------------

    const [backendOnline, setBackendOnline] = useState(false);

    const [loading, setLoading] = useState(false);

    const [error, setError] = useState("");


    // -----------------------------------
    // VOICE CALL STATUS
    // -----------------------------------

    const [callActive, setCallActive] = useState(false);

    const [voiceStatus, setVoiceStatus] = useState("Ready");

    const [voiceEnabled, setVoiceEnabled] = useState(true);

    const [callDuration, setCallDuration] = useState(0);

    const [audioEnergy, setAudioEnergy] = useState(0);


    // -----------------------------------
    // BUSINESS ANALYTICS
    // -----------------------------------

    const [analytics, setAnalytics] = useState(
        DEFAULT_ANALYTICS
    );

    const [callHistory, setCallHistory] = useState([]);

    const [analyticsLoading, setAnalyticsLoading] =
        useState(false);

    const [analyticsError, setAnalyticsError] =
        useState("");

    const [lastUpdated, setLastUpdated] =
        useState(null);


    // -----------------------------------
    // HISTORICAL SESSION DETAILS
    // -----------------------------------

    const [selectedCall, setSelectedCall] =
        useState(null);

    const [historicalTurns, setHistoricalTurns] =
        useState([]);

    const [historyLoading, setHistoryLoading] =
        useState(false);

    const [historyError, setHistoryError] =
        useState("");


    // -----------------------------------
    // DASHBOARD NAVIGATION
    // -----------------------------------

    const [activeTab, setActiveTab] = useState("live");
    // ===================================
// TELEPHONE ANALYTICS
// ===================================

const [telephoneAnalytics, setTelephoneAnalytics] =
    useState(null);


// ===================================
// MONITOR TELEPHONE ANALYTICS
// ===================================

useEffect(() => {

    if (!backendOnline) {

        setTelephoneAnalytics(null);

        return;
    }

    let cancelled = false;

    let busy = false;

    const controller = new AbortController();

    async function refreshTelephoneAnalytics() {

        if (busy) return;

        busy = true;

        try {

            const response = await fetch(

                `${API_URL}/telephony/analytics`,

                {
                    signal: controller.signal
                }

            );

            if (!response.ok) {

                throw new Error(
                    "Telephone analytics unavailable."
                );
            }

            const data = await response.json();

            if (!cancelled) {

                setTelephoneAnalytics(data);
            }

        } catch {

            if (!cancelled) {

                setTelephoneAnalytics(null);
            }

        } finally {

            busy = false;
        }
    }

    refreshTelephoneAnalytics();

    const interval = setInterval(
        refreshTelephoneAnalytics,
        5000
    );

    return () => {

        cancelled = true;

        controller.abort();

        clearInterval(interval);
    };

}, [backendOnline]);

    // ===================================
    // 4. DEFINE REFERENCES
    // ===================================

    const messagesEndRef = useRef(null);

    const sessionRef = useRef(null);

    const streamRef = useRef(null);

    const controllerRef = useRef(null);

    const busyRef = useRef(false);

    const callStartRef = useRef(null);

    const analyticsBusyRef = useRef(false);

    const historyRequestRef = useRef(0);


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

    }, [messages, loading, activeTab]);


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
    // 8. FETCH ANALYTICS PERIODICALLY
    // ===================================

    useEffect(() => {

        if (!backendOnline) return;

        const controller = new AbortController();

        refreshDashboard(controller.signal);

        const interval = setInterval(() => {

            refreshDashboard(controller.signal);

        }, 5000);

        return () => {

            clearInterval(interval);

            controller.abort();

        };

    }, [backendOnline]);


    // ===================================
    // 9. CLEAN UP ON COMPONENT REMOVAL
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
    // 10. FORMAT DISPLAY VALUES
    // ===================================

    function formatDuration(seconds) {

        if (seconds === null || seconds === undefined) {

            return "-";

        }

        const totalSeconds = Math.max(
            0,
            Math.floor(Number(seconds) || 0)
        );

        const minutes = Math.floor(
            totalSeconds / 60
        );

        const remainingSeconds = totalSeconds % 60;

        return (

            String(minutes).padStart(2, "0") +

            ":" +

            String(remainingSeconds).padStart(2, "0")

        );
    }


    function formatLatency(value) {

        return (Number(value) || 0).toFixed(3);

    }


    function formatIntent(value) {

        if (!value) return "-";

        return value.replaceAll("_", " ");

    }


    function formatDate(value) {

        if (!value) return "-";

        // SQLite CURRENT_TIMESTAMP uses UTC.

        const normalized = value.includes("T")

            ? value

            : value.replace(" ", "T") + "Z";

        const date = new Date(normalized);

        if (Number.isNaN(date.getTime())) {

            return value;

        }

        return date.toLocaleString();
    }


    // ===================================
    // 11. CHECK API RESPONSE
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
    // 12. FETCH BUSINESS ANALYTICS
    // ===================================

    async function refreshDashboard(signal) {

        // Avoid overlapping polling requests.

        if (analyticsBusyRef.current) return;

        analyticsBusyRef.current = true;

        setAnalyticsLoading(true);

        try {

            const [analyticsResponse, historyResponse] =

                await Promise.all([

                    fetch(
                        `${API_URL}/analytics`,
                        { signal }
                    ),

                    fetch(
                        `${API_URL}/calls`,
                        { signal }
                    )

                ]);

            await checkResponse(analyticsResponse);

            await checkResponse(historyResponse);

            const analyticsData =
                await analyticsResponse.json();

            const historyData =
                await historyResponse.json();

            signal?.throwIfAborted();

            setAnalytics({

                ...DEFAULT_ANALYTICS,

                ...analyticsData

            });

            setCallHistory(

                Array.isArray(historyData)

                    ? historyData

                    : []

            );

            setLastUpdated(new Date());

            setAnalyticsError("");

        } catch (error) {

            if (error.name !== "AbortError") {

                setAnalyticsError(
                    "Unable to retrieve dashboard data."
                );

            }

        } finally {

            analyticsBusyRef.current = false;

            setAnalyticsLoading(false);

        }
    }


    // ===================================
    // 13. RETRIEVE HISTORICAL CALL
    // ===================================

    async function viewCallHistory(id) {

        const requestId = ++historyRequestRef.current;

        setHistoryLoading(true);

        setHistoryError("");

        setSelectedCall(null);

        setHistoricalTurns([]);

        try {

            const encodedId = encodeURIComponent(id);

            const [callResponse, transcriptResponse] =

                await Promise.all([

                    fetch(
                        `${API_URL}/calls/${encodedId}`
                    ),

                    fetch(
                        `${API_URL}/calls/${encodedId}/transcript`
                    )

                ]);

            await checkResponse(callResponse);

            await checkResponse(transcriptResponse);

            const callData =
                await callResponse.json();

            const transcriptData =
                await transcriptResponse.json();

            // Ignore outdated requests.

            if (
                requestId !== historyRequestRef.current
            ) return;

            setSelectedCall(callData);

            setHistoricalTurns(

                transcriptData.turns || []

            );

        } catch (error) {

            if (
                requestId === historyRequestRef.current
            ) {

                setHistoryError(error.message);

            }

        } finally {

            if (
                requestId === historyRequestRef.current
            ) {

                setHistoryLoading(false);

            }

        }
    }


    // ===================================
    // 14. CLOSE HISTORICAL SESSION DETAILS
    // ===================================

    function closeHistoryDetails() {

        historyRequestRef.current += 1;

        setSelectedCall(null);

        setHistoricalTurns([]);

        setHistoryLoading(false);

        setHistoryError("");

    }


    // ===================================
    // 15. END BACKEND SESSION
    // ===================================

    async function closeBackendSession(id) {

        if (!id) return true;

        try {

            const encodedId = encodeURIComponent(id);

            const response = await fetch(

                `${API_URL}/calls/${encodedId}/end`,

                {

                    method: "POST",

                    signal: AbortSignal.timeout(10000)

                }

            );

            await checkResponse(response);

            console.log("[CALL] Backend session closed");

            await refreshDashboard();

            return true;

        } catch {

            setError(

                "The local conversation ended, but " +

                "backend session cleanup could not be confirmed."

            );

            return false;

        }
    }


    // ===================================
    // 16. GENERATE AND PLAY AI SPEECH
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

                signal

            }

        );

        await checkResponse(response);

        signal?.throwIfAborted();

        const measuredLatency = Number(

            response.headers.get("X-TTS-Latency")

        );

        setTtsLatency(

            Number.isFinite(measuredLatency)

                ? measuredLatency

                : 0

        );

        const audioBlob = await response.blob();

        signal?.throwIfAborted();

        const audioUrl = URL.createObjectURL(audioBlob);

        const audio = new Audio(audioUrl);

        setVoiceStatus("Speaking...");

        let cancelPlayback;

        try {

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
    // 17. PROCESS CUSTOMER MESSAGE
    // ===================================

    async function processMessage(

        customerMessage,

        source = "text",

        signal

    ) {

        signal?.throwIfAborted();

        if (!customerMessage.trim()) return null;

        // Create a client-side session ID before
        // sending the first request.

        if (!sessionRef.current) {

            sessionRef.current = crypto.randomUUID();

            setSessionId(sessionRef.current);

        }

        const currentSessionId = sessionRef.current;

        setMessages(previous => [

            ...previous,

            {

                role: "customer",

                text: customerMessage,

                source

            }

        ]);

        setVoiceStatus("Thinking...");

        // Do not abort a submitted business operation
        // halfway through processing. Wait for its result
        // before performing backend session cleanup.

        const response = await fetch(

            `${API_URL}/chat`,

            {

                method: "POST",

                headers: {

                    "Content-Type": "application/json"

                },

                body: JSON.stringify({

                    message: customerMessage,

                    session_id: currentSessionId

                })

            }

        );

        await checkResponse(response);

        const result = await response.json();

        sessionRef.current = result.session_id;

        setSessionId(result.session_id);

        setIntent(result.intent);

        setLatency(result.latency);

        setMessages(previous => [

            ...previous,

            {

                role: "agent",

                text: result.response

            }

        ]);

        // Refresh persisted session metrics.

        refreshDashboard();

        signal?.throwIfAborted();

        // Voice calls always speak the response.

        if (source === "voice" || voiceEnabled) {

            await speakResponse(

                result.response,

                signal

            );

        }

        return result;
    }


    // ===================================
    // 18. TRANSCRIBE CUSTOMER AUDIO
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

        const formData = new FormData();

        formData.append(

            "file",

            audioBlob,

            `customer.${extension}`

        );

        const response = await fetch(

            `${API_URL}/transcribe`,

            {

                method: "POST",

                body: formData,

                signal

            }

        );

        await checkResponse(response);

        const result = await response.json();

        signal?.throwIfAborted();

        setSttLatency(result.latency);

        return result.text;
    }


    // ===================================
    // 19. RESET CONVERSATION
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
    // 20. START AUTOMATIC VOICE CALL
    // ===================================

    async function startCall() {

        if (

            busyRef.current ||

            !backendOnline

        ) return;

        busyRef.current = true;

        setLoading(true);

        // Close a previous text conversation before
        // starting a separate voice session.

        if (sessionRef.current) {

            const closed = await closeBackendSession(
                sessionRef.current
            );

            if (!closed) {

                busyRef.current = false;

                setLoading(false);

                return;

            }

        }

        resetConversation();

        setActiveTab("live");

        setCallActive(true);

        callStartRef.current = performance.now();

        const controller = new AbortController();

        controllerRef.current = controller;

        const signal = controller.signal;

        let stream = null;


        try {

            // -----------------------------------
            // REQUEST MICROPHONE ACCESS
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
            // PLAY INITIAL GREETING
            // -----------------------------------

            stream.getAudioTracks().forEach(

                track => track.enabled = false

            );

            await speakResponse(

                GREETING,

                signal

            );


            // -----------------------------------
            // AUTOMATIC CONVERSATION LOOP
            // -----------------------------------

            while (!signal.aborted) {

                stream.getAudioTracks().forEach(

                    track => track.enabled = true

                );

                setLoading(false);

                const audioBlob =

                    await recordUntilSilence(

                        stream,

                        {

                            signal,

                            onStatus: setVoiceStatus,

                            onEnergy: setAudioEnergy

                        }

                    );

                signal.throwIfAborted();

                if (!audioBlob) continue;


                // Disable microphone while processing.

                stream.getAudioTracks().forEach(

                    track => track.enabled = false

                );

                setAudioEnergy(0);

                setLoading(true);


                // -----------------------------------
                // SPEECH-TO-TEXT
                // -----------------------------------

                const transcription =

                    await transcribeRecording(

                        audioBlob,

                        signal

                    );

                if (!transcription.trim()) continue;


                // -----------------------------------
                // PROCESS CUSTOMER MESSAGE
                // -----------------------------------

                const result = await processMessage(

                    transcription,

                    "voice",

                    signal

                );


                // -----------------------------------
                // AUTOMATIC CALL TERMINATION
                // -----------------------------------

                // The backend determines whether
                // the conversation should end.

                if (result?.end_call === true) {

                    setVoiceStatus("Ending call...");

                    break;

                }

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

            // -----------------------------------
            // RELEASE LOCAL CALL RESOURCES
            // -----------------------------------

            controller.abort();

            stream?.getTracks().forEach(

                track => track.stop()

            );

            streamRef.current = null;

            controllerRef.current = null;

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

            callStartRef.current = null;

            setAudioEnergy(0);

            setVoiceStatus("Closing session...");


            // -----------------------------------
            // CLOSE BACKEND CALL SESSION
            // -----------------------------------

            const closed = await closeBackendSession(

                sessionRef.current

            );

            if (closed) {

                sessionRef.current = null;

            }

            busyRef.current = false;

            setCallActive(false);

            setLoading(false);

            setVoiceStatus(

                closed

                    ? "Call ended"

                    : "Call ended; cleanup unconfirmed"

            );

            console.log("[CALL] Conversation ended");

        }
    }


    // ===================================
    // 21. MANUALLY END VOICE CALL
    // ===================================

    function endCall() {

        setVoiceStatus("Ending call...");

        // Stop recording and playback immediately.

        controllerRef.current?.abort();

        streamRef.current?.getTracks().forEach(

            track => track.stop()

        );

        setAudioEnergy(0);

        // Backend cleanup is performed by the
        // finally block in startCall().

    }


    // ===================================
    // 22. HANDLE TEXT CONVERSATION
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

            if (result?.end_call === true) {

                conversationEnded =

                    await closeBackendSession(

                        sessionRef.current

                    );

                if (conversationEnded) {

                    sessionRef.current = null;

                }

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
    // 23. START NEW TEXT CONVERSATION
    // ===================================

    async function newConversation() {

        if (busyRef.current) return;

        busyRef.current = true;

        setLoading(true);

        try {

            if (sessionRef.current) {

                const closed = await closeBackendSession(

                    sessionRef.current

                );

                if (!closed) return;

            }

            resetConversation();

            setVoiceStatus("Ready");

        } finally {

            busyRef.current = false;

            setLoading(false);

        }
    }


    // ===================================
    // 24. BUILD ANALYTICS PANEL
    // ===================================

    function renderAnalytics() {

        const distribution =
            analytics.intent_distribution || [];

        const totalTurns = Math.max(

            analytics.total_turns || 0,

            1

        );

        return (

            <section className="analytics-panel">

                <div className="panel-heading">

                    <div>

                        <h2>Business Analytics</h2>

                        <p>

                            Persistent session and API metrics

                        </p>

                    </div>

                    <button

                        className="dashboard-button"

                        onClick={() => refreshDashboard()}

                        disabled={analyticsLoading}

                    >

                        {analyticsLoading

                            ? "Refreshing..."

                            : "Refresh"}

                    </button>

                </div>

                {analyticsError && (

                    <p className="error">

                        {analyticsError}

                    </p>

                )}

                <div className="analytics-grid">

                    <div className="metric-card">

                        <p>Total Sessions</p>

                        <h2>{analytics.total_sessions}</h2>

                    </div>

                    <div className="metric-card">

                        <p>Active Sessions</p>

                        <h2>{analytics.active_sessions}</h2>

                    </div>

                    <div className="metric-card">

                        <p>Ended Sessions</p>

                        <h2>{analytics.ended_sessions}</h2>

                    </div>

                    <div className="metric-card">

                        <p>Conversation Turns</p>

                        <h2>{analytics.total_turns}</h2>

                    </div>

                    <div className="metric-card">

                        <p>Average API Latency</p>

                        <h2>

                            {formatLatency(

                                analytics.average_latency

                            )} s

                        </h2>

                    </div>

                    <div className="metric-card">

                        <p>Average Session Duration</p>

                        <h2>

                            {formatDuration(

                                analytics.average_session_duration

                            )}

                        </h2>

                    </div>

                    <div className="metric-card">

                        <p>Minimum API Latency</p>

                        <h2>

                            {formatLatency(

                                analytics.minimum_latency

                            )} s

                        </h2>

                    </div>

                    <div className="metric-card">

                        <p>Maximum API Latency</p>

                        <h2>

                            {formatLatency(

                                analytics.maximum_latency

                            )} s

                        </h2>

                    </div>

                </div>


                {/* INTENT DISTRIBUTION */}

                <div className="distribution-panel">

                    <h3>Intent Distribution</h3>

                    {distribution.length === 0 && (

                        <p className="muted-text">

                            No conversation data available.

                        </p>

                    )}

                    {distribution.map(item => {

                        const percentage =

                            item.count / totalTurns * 100;

                        return (

                            <div

                                className="distribution-item"

                                key={item.intent}

                            >

                                <div className="distribution-label">

                                    <span>

                                        {formatIntent(item.intent)}

                                    </span>

                                    <span>

                                        {item.count} turns

                                        {" · "}

                                        {percentage.toFixed(1)}%

                                    </span>

                                </div>

                                <div className="distribution-track">

                                    <div

                                        className="distribution-fill"

                                        style={{

                                            width: `${Math.min(

                                                percentage,

                                                100

                                            )}%`

                                        }}

                                    />

                                </div>

                            </div>

                        );

                    })}

                </div>

                <p className="muted-text">

                    Last updated:{" "}

                    {lastUpdated

                        ? lastUpdated.toLocaleTimeString()

                        : "-"}

                </p>

            </section>

        );
    }


    // ===================================
    // 25. BUILD CALL HISTORY PANEL
    // ===================================

    function renderCallHistory() {

        return (

            <section className="history-panel">

                <div className="panel-heading">

                    <div>

                        <h2>Conversation History</h2>

                        <p>

                            Persistent session records

                        </p>

                    </div>

                    <button

                        className="dashboard-button"

                        onClick={() => refreshDashboard()}

                        disabled={analyticsLoading}

                    >

                        Refresh

                    </button>

                </div>

                {analyticsError && (

                    <p className="error">

                        {analyticsError}

                    </p>

                )}

                {callHistory.length === 0 ? (

                    <p className="empty-state">

                        No conversations have been recorded.

                        Start a new conversation.

                    </p>

                ) : (

                    <div className="history-table-wrapper">

                        <table className="history-table">

                            <thead>

                                <tr>

                                    <th>Session</th>

                                    <th>Started</th>

                                    <th>Status</th>

                                    <th>Duration</th>

                                    <th>Details</th>

                                </tr>

                            </thead>

                            <tbody>

                                {callHistory.map(call => (

                                    <tr key={call.session_id}>

                                        <td title={call.session_id}>

                                            {call.session_id.slice(0, 12)}

                                            ...

                                        </td>

                                        <td>

                                            {formatDate(call.started_at)}

                                        </td>

                                        <td>

                                            <span className={

                                                `session-badge ${call.status}`

                                            }>

                                                {call.status}

                                            </span>

                                        </td>

                                        <td>

                                            {formatDuration(

                                                call.duration_seconds

                                            )}

                                        </td>

                                        <td>

                                            <button

                                                className="dashboard-button"

                                                onClick={() =>

                                                    viewCallHistory(

                                                        call.session_id

                                                    )

                                                }

                                            >

                                                View

                                            </button>

                                        </td>

                                    </tr>

                                ))}

                            </tbody>

                        </table>

                    </div>

                )}


                {/* HISTORICAL SESSION DETAILS */}

                {historyLoading && (

                    <p className="muted-text">

                        Loading session details...

                    </p>

                )}

                {historyError && (

                    <p className="error">

                        {historyError}

                    </p>

                )}

                {selectedCall && (

                    <div className="history-details">

                        <div className="panel-heading">

                            <h3>Session Details</h3>

                            <button

                                className="dashboard-button"

                                onClick={closeHistoryDetails}

                            >

                                Close

                            </button>

                        </div>

                        <p className="session-identifier">

                            {selectedCall.session_id}

                        </p>

                        <div className="history-summary">

                            <h3>Automatic Summary</h3>

                            <p>

                                {selectedCall.summary ||

                                    "Summary available after the session ends."}

                            </p>

                        </div>

                        <h3>Recorded Conversation Events</h3>

                        <p className="muted-text">

                            Personal conversation content is

                            withheld in persistent storage.

                        </p>

                        {historicalTurns.map(turn => (

                            <div

                                className="historical-turn"

                                key={turn.turn_id}

                            >

                                <div className="distribution-label">

                                    <strong>

                                        {formatIntent(turn.intent)}

                                    </strong>

                                    <span>

                                        {formatLatency(turn.latency)} s

                                    </span>

                                </div>

                                <p>{turn.customer_message}</p>

                                <p>{turn.agent_response}</p>

                                <small>

                                    {formatDate(turn.created_at)}

                                </small>

                            </div>

                        ))}

                    </div>

                )}

            </section>

        );
    }


    // ===================================
    // 26. BUILD USER INTERFACE
    // ===================================

      // ===================================
    // 26. BUILD USER INTERFACE
    // ===================================

    return (

        <div className="dashboard">

            {/* ===================================
                26.1. SIDEBAR
            =================================== */}

            <aside className="sidebar">

                <div className="brand">

                    <div className="brand-icon">

                        <svg
                            width="26"
                            height="26"
                            viewBox="0 0 24 24"
                            fill="none"
                            stroke="currentColor"
                            strokeWidth="1.8"
                            strokeLinecap="round"
                            strokeLinejoin="round"
                            aria-hidden="true"
                        >
                            <path d="M2 12h4l3-8 5 16 3-8h5" />
                        </svg>

                    </div>

                    <div>

                        <h2>CALL / AI</h2>

                        <p>Business Calling Agent</p>

                    </div>

                </div>

                <p className="sidebar-label">

                    Workspace

                </p>

                <nav
                    className="dashboard-tabs"
                    aria-label="Dashboard navigation"
                >

                    <button

                        className={
                            activeTab === "live"
                                ? "tab-button selected"
                                : "tab-button"
                        }

                        aria-pressed={activeTab === "live"}

                        onClick={() => setActiveTab("live")}

                    >

                        <span className="nav-icon">

                            <svg width="19" height="19"
                                viewBox="0 0 24 24"
                                fill="none"
                                stroke="currentColor"
                                strokeWidth="1.7"
                                aria-hidden="true">

                                <path d="M21 11.5a8.4 8.4 0 0 1-9 8.5
                                10 10 0 0 1-3-.5L3 21l1.5-5
                                A8.5 8.5 0 1 1 21 11.5Z" />

                            </svg>

                        </span>

                        Live Conversation

                    </button>


                    <button

                        className={
                            activeTab === "telephone"
                                ? "tab-button selected"
                                : "tab-button"
                        }

                        aria-pressed={activeTab === "telephone"}

                        onClick={() =>
                            setActiveTab("telephone")
                        }

                    >

                        <span className="nav-icon">

                            <svg width="19" height="19"
                                viewBox="0 0 24 24"
                                fill="none"
                                stroke="currentColor"
                                strokeWidth="1.7"
                                strokeLinecap="round"
                                strokeLinejoin="round"
                                aria-hidden="true">

                                <path d="M22 16.9v3a2 2 0 0 1-2.2 2
                                A19.8 19.8 0 0 1 2.1 4.2 2 2 0 0 1
                                4.1 2h3a2 2 0 0 1 2 1.7l.5 3.4
                                a2 2 0 0 1-.6 2L7.8 10.3a16 16 0
                                0 0 5.9 5.9l1.2-1.2a2 2 0 0 1
                                2-.6l3.4.5a2 2 0 0 1 1.7 2Z" />

                            </svg>

                        </span>

                        Telephone

                    </button>


                    <button

                        className={
                            activeTab === "analytics"
                                ? "tab-button selected"
                                : "tab-button"
                        }

                        aria-pressed={activeTab === "analytics"}

                        onClick={() => {

                            setActiveTab("analytics");

                            refreshDashboard();

                        }}

                    >

                        <span className="nav-icon">

                            <svg width="19" height="19"
                                viewBox="0 0 24 24"
                                fill="none"
                                stroke="currentColor"
                                strokeWidth="1.7"
                                strokeLinecap="round"
                                aria-hidden="true">

                                <path d="M4 19V12M10 19V5
                                M16 19V9M22 19H2" />

                            </svg>

                        </span>

                        Analytics

                    </button>


                    <button

                        className={
                            activeTab === "history"
                                ? "tab-button selected"
                                : "tab-button"
                        }

                        aria-pressed={activeTab === "history"}

                        onClick={() => {

                            setActiveTab("history");

                            refreshDashboard();

                        }}

                    >

                        <span className="nav-icon">

                            <svg width="19" height="19"
                                viewBox="0 0 24 24"
                                fill="none"
                                stroke="currentColor"
                                strokeWidth="1.7"
                                strokeLinecap="round"
                                aria-hidden="true">

                                <circle cx="12" cy="12" r="9" />

                                <path d="M12 7v5l3 2" />

                            </svg>

                        </span>

                        Call History

                    </button>

                </nav>


                

            </aside>


            {/* ===================================
                26.2. MAIN WORKSPACE
            =================================== */}

            <main className="workspace">

                <header className="header">

                    <div>

                        <div className="eyebrow">

                            Customer Operations

                        </div>

                        <h1>

                            {
                                activeTab === "telephone"
                                    ? "Telephone Management"

                                    : activeTab === "analytics"
                                        ? "Business Analytics"

                                        : activeTab === "history"
                                            ? "Conversation History"

                                            : "AI Calling Workspace"
                            }

                        </h1>

                        <p>

                            Intelligent customer support,
                            voice and business automation.

                        </p>

                    </div>

                    <div className="header-actions">

                        <span className={
                            backendOnline
                                ? "status online"
                                : "status offline"
                        }>

                            {backendOnline
                                ? "System Online"
                                : "System Offline"}

                        </span>

                    </div>

                </header>


                {/* ===================================
                    26.3. TELEPHONE OVERVIEW
                =================================== */}

                <p className="section-label">

                    Telephone Overview

                </p>

                <section
                    className="overview-grid"
                    aria-label="Telephone statistics"
                >

                    <div className="metric-card">

                        <p>Total SIP Calls</p>

                        <h2>
                            {telephoneAnalytics?.total_calls ?? "—"}
                        </h2>

                        <small>Recorded telephone sessions</small>

                    </div>

                    <div className="metric-card">

                        <p>Inbound Calls</p>

                        <h2>
                            {telephoneAnalytics?.inbound_calls ?? "—"}
                        </h2>

                        <small>Incoming SIP conversations</small>

                    </div>

                    <div className="metric-card">

                        <p>Outbound Calls</p>

                        <h2>
                            {telephoneAnalytics?.outbound_calls ?? "—"}
                        </h2>

                        <small>Agent-initiated calls</small>

                    </div>

                    <div className="metric-card highlight">

                        <p>Active Sessions</p>

                        <h2>
                            {telephoneAnalytics?.active_calls ?? "—"}
                        </h2>

                        <small>Recorded open SIP sessions</small>

                    </div>

                </section>


                {/* ===================================
                    26.4. PERFORMANCE METRICS
                =================================== */}

                <p className="section-label">

                    AI Performance

                </p>

                <section className="metrics">

                    <div className="metric-card">

                        <p>Speech Recognition</p>

                        <h2>

                            {sttLatency
                                ? `${Math.round(sttLatency * 1000)} ms`
                                : "—"}

                        </h2>

                        <small>Whisper STT</small>

                    </div>

                    <div className="metric-card">

                        <p>Agent Response</p>

                        <h2>

                            {latency
                                ? `${Math.round(latency * 1000)} ms`
                                : "—"}

                        </h2>

                        <small>Qwen · LangGraph</small>

                    </div>

                    <div className="metric-card">

                        <p>Speech Synthesis</p>

                        <h2>

                            {ttsLatency
                                ? `${Math.round(ttsLatency * 1000)} ms`
                                : "—"}

                        </h2>

                        <small>Piper TTS</small>

                    </div>

                </section>


                {/* ===================================
                    26.5. ACTIVE BROWSER CALL
                =================================== */}

                {callActive && activeTab !== "live" && (

                    <div className="active-call-banner">

                        <span>

                            Browser voice call active ·{" "}

                            {formatDuration(callDuration)}

                        </span>

                        <button

                            className="stop-recording"

                            onClick={endCall}

                        >

                            End Call

                        </button>

                    </div>

                )}


                {/* ===================================
                    26.6. LIVE CONVERSATION
                =================================== */}

                {activeTab === "live" && (

                    <div className="live-grid">

                        {/* CONVERSATION TRANSCRIPT */}

                        <section className="chat-container">

                            <div className="chat-header">

                                <div>

                                    <h2>Live Conversation</h2>

                                    <small className="muted-text">

                                        Browser AI assistant

                                    </small>

                                </div>

                                <button

                                    onClick={newConversation}

                                    disabled={callActive || loading}

                                >

                                    + New Conversation

                                </button>

                            </div>


                            <div
                                className="messages"
                                role="log"
                                aria-live="polite"
                            >

                                {messages.map((item, index) => (

                                    <div

                                        key={index}

                                        className={`message ${item.role}`}

                                    >

                                        <span className="message-role">

                                            {item.role === "agent"

                                                ? "AI Assistant"

                                                : item.source === "voice"

                                                    ? "Customer · Voice"

                                                    : "Customer"}

                                        </span>

                                        <p>{item.text}</p>

                                    </div>

                                ))}

                                {loading && (

                                    <div className="message agent">

                                        <span className="message-role">

                                            AI Assistant

                                        </span>

                                        {voiceStatus}

                                    </div>

                                )}

                                <div ref={messagesEndRef} />

                            </div>


                            {error && (

                                <p
                                    className="error"
                                    role="alert"
                                >

                                    {error}

                                </p>

                            )}


                            <form

                                className="input-container"

                                onSubmit={sendMessage}

                            >

                                <input

                                    type="text"

                                    aria-label="Customer message"

                                    placeholder="Type your message..."

                                    value={message}

                                    onChange={event =>
                                        setMessage(event.target.value)
                                    }

                                    disabled={
                                        callActive ||
                                        loading ||
                                        !backendOnline
                                    }

                                />

                                <button

                                    type="submit"

                                    disabled={

                                        callActive ||

                                        loading ||

                                        !backendOnline ||

                                        !message.trim()

                                    }

                                >

                                    Send

                                </button>

                            </form>

                        </section>


                        {/* BROWSER VOICE CONSOLE */}

                        <section className="voice-panel">

                            <div className={

                                callActive

                                    ? "microphone-icon call-active"

                                    : "microphone-icon"

                            }>

                                <svg

                                    width="34"

                                    height="34"

                                    viewBox="0 0 24 24"

                                    fill="none"

                                    stroke="currentColor"

                                    strokeWidth="1.7"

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


                            <h2>Voice Assistant</h2>

                            <div className="call-duration">

                                {formatDuration(callDuration)}

                            </div>

                            <p
                                className="voice-status"
                                role="status"
                            >

                                {voiceStatus}

                            </p>


                            <div

                                className="energy-meter"

                                aria-label="Microphone activity"

                            >

                                <div

                                    className="energy-fill"

                                    style={{

                                        width: `${Math.min(
                                            Math.max(audioEnergy * 1000, 0),
                                            100
                                        )}%`

                                    }}

                                />

                            </div>


                            <p className="detected-intent">

                                Intent: {formatIntent(intent)}

                            </p>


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

                    </div>

                )}


                {/* ===================================
                    26.7. SIP TELEPHONE MANAGEMENT
                =================================== */}

                <div hidden={activeTab !== "telephone"}>

                    <TelephonyPanel />

                </div>


                {/* ===================================
                    26.8. BUSINESS ANALYTICS
                =================================== */}

                {activeTab === "analytics" &&

                    renderAnalytics()}


                {/* ===================================
                    26.9. CALL HISTORY
                =================================== */}

                {activeTab === "history" &&

                    renderCallHistory()}


                {/* ===================================
                    26.10. FOOTER
                =================================== */}

                <footer>

                    <span>

                        Session: {sessionId || "Not started"}

                    </span>

                    <p>

                        Qwen · LangGraph · FastAPI · Whisper ·
                        Piper · SQLite · Asterisk

                    </p>

                </footer>

            </main>

        </div>

    );

}


// ===================================
// 27. EXPORT APPLICATION
// ===================================

export default App;