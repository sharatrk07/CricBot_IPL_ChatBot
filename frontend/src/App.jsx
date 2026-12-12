"use client"

import { useState, useEffect, useRef } from "react"
import Login from "./Login"
import axios from "axios"
import Table from "./Components/Table"
import TypingIndicator from "./Components/TypingIndicator"

const API_URL = process.env.REACT_APP_API_URL || "http://localhost:8081"
const REQUEST_TIMEOUT_MS = 45000
const NO_ANSWER_TEXT = "Sorry, I couldn't get an answer for that. Please try rephrasing your question."

// One id per browser tab so the bot's per-conversation memory is never shared between users.
function getSessionId() {
  let id = sessionStorage.getItem("cricbot_session_id")
  if (!id) {
    id = window.crypto?.randomUUID?.() || `s-${Date.now()}-${Math.random().toString(36).slice(2)}`
    sessionStorage.setItem("cricbot_session_id", id)
  }
  return id
}

function App() {
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState("")
  const [isDropdownOpen, setIsDropdownOpen] = useState(false)
  const [isLoggedIn, setIsLoggedIn] = useState(false)
  const [showLoginSuccess, setShowLoginSuccess] = useState(false)
  const [username, setUsername] = useState("")
  const [showScrollButton, setShowScrollButton] = useState(false)
  const [showGreeting, setShowGreeting] = useState(true)
  const [isTyping, setIsTyping] = useState(false)
  const inputRef = useRef(null)
  const messagesEndRef = useRef(null)
  const abortControllerRef = useRef(null)

  // Keep the message box ready: after login, and after each reply (it is disabled while the bot types,
  // which drops focus).
  useEffect(() => {
    if (isLoggedIn && !isTyping) inputRef.current?.focus({ preventScroll: true })
  }, [isLoggedIn, isTyping])

  // Typing after clicking elsewhere on the page goes to the message box too.
  useEffect(() => {
    const focusOnType = (e) => {
      const inField = ["INPUT", "TEXTAREA"].includes(document.activeElement?.tagName)
      if (!inField && e.key.length === 1 && e.key !== " " && !e.ctrlKey && !e.metaKey && !e.altKey) {
        inputRef.current?.focus({ preventScroll: true })
      }
    }
    window.addEventListener("keydown", focusOnType)
    return () => window.removeEventListener("keydown", focusOnType)
  }, [])

  useEffect(() => {
    scrollToBottom()
  }, [messages])

  // Cleanup function for ongoing requests when component unmounts
  useEffect(() => {
    return () => {
      if (abortControllerRef.current) {
        abortControllerRef.current.abort()
      }
    }
  }, [])

  // Offer the "Latest message" button once the user has scrolled up from the end.
  const handleScroll = (e) => {
    const { scrollTop, scrollHeight, clientHeight } = e.currentTarget
    setShowScrollButton(scrollHeight - scrollTop - clientHeight > 100)
  }

  const scrollToBottom = () => {
    if (messagesEndRef.current) {
      messagesEndRef.current.scrollIntoView({
        behavior: "smooth",
        block: "end",
      })
    }
  }

  const getData = async (prompt) => {
    if (!prompt.trim()) return

    // A new question cancels any request still in flight.
    if (abortControllerRef.current) abortControllerRef.current.abort()
    abortControllerRef.current = new AbortController()
    const { signal } = abortControllerRef.current

    const addBotMessage = (message) => setMessages((prev) => [...prev, { sender: "bot", ...message }])

    setMessages((prev) => [...prev, { content: prompt, sender: "user" }])
    setIsTyping(true)
    setShowGreeting(false)

    try {
      // One call: the gateway tries Rasa (Firestore) first, then the ESPNcricinfo fallback.
      const { data } = await axios.post(
        `${API_URL}/chat`,
        { message: prompt, session_id: getSessionId() },
        { signal, timeout: REQUEST_TIMEOUT_MS },
      )
      if (data.prefix) addBotMessage({ content: data.prefix, isTable: false })
      if (data.type === "table" && Array.isArray(data.data) && data.data.length > 0) {
        addBotMessage({ content: data.data, isTable: true })
      } else {
        addBotMessage({ content: data.text || NO_ANSWER_TEXT, isTable: false, suggestions: data.suggestions })
      }
    } catch (error) {
      if (!axios.isCancel(error)) {
        console.error("Chat request failed:", error)
        const data = error.response?.data
        addBotMessage({ content: data?.text || NO_ANSWER_TEXT, isTable: false, suggestions: data?.suggestions })
      }
    } finally {
      if (!signal.aborted) {
        setIsTyping(false)
        setTimeout(scrollToBottom, 100)
      }
    }
  }

  const handleSend = () => {
    if (input.trim()) {
      getData(input)
      setInput("")
    }
  }

  const handleLogout = () => {
    // Cancel any ongoing request when logging out
    if (abortControllerRef.current) {
      abortControllerRef.current.abort()
    }

    setIsLoggedIn(false)
    setShowLoginSuccess(false)
    setUsername("")
    setMessages([])
    setShowGreeting(true)
    setIsTyping(false)
  }

  const onLoginSuccess = (displayName) => {
    setIsLoggedIn(true)
    setShowLoginSuccess(true)
    setUsername(displayName)
    setTimeout(() => setShowLoginSuccess(false), 3000)
  }

  if (!isLoggedIn) {
    return <Login onLoginSuccess={onLoginSuccess} />
  }

  return (
    <div className="flex flex-col h-screen bg-gray-900">
      {showLoginSuccess && (
        <div className="bg-gray-800 text-green-400 p-3 text-center shadow-lg animate-fadeIn">
          <div className="flex items-center justify-center">
            <svg
              className="w-6 h-6 mr-2"
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
              xmlns="http://www.w3.org/2000/svg"
            >
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M5 13l4 4L19 7"></path>
            </svg>
            <span className="font-semibold text-lg">Welcome back, {username}!</span>
          </div>
        </div>
      )}

      <header className="flex justify-between items-center p-4 bg-gray-800 shadow-md">
        <div className="flex items-center">
          <div className="w-10 h-10 mr-3 relative">
            <div className="w-10 h-10 rounded-full bg-gray-700 flex items-center justify-center">
              {/* Message Circle Icon */}
              <svg
                width="24"
                height="24"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
                className="text-white"
              >
                <path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z"></path>
              </svg>
            </div>
          </div>
          <h1 className="text-2xl font-bold text-white font-sans tracking-wide">CricBot</h1>
        </div>
        <div className="relative group">
          <button
            onClick={() => setIsDropdownOpen(!isDropdownOpen)}
            className="w-10 h-10 rounded-full bg-gray-700 flex items-center justify-center hover:bg-gray-600 transition-colors text-white shadow-md"
          >
            👤
          </button>
          <div
            className={`absolute right-0 mt-2 w-40 bg-gray-800 rounded-md shadow-lg py-1 z-10 border border-gray-700 ${isDropdownOpen ? "opacity-100 visible" : "opacity-0 invisible"} transition-all duration-300`}
          >
            <div className="px-4 py-2 text-sm text-gray-300 border-b border-gray-700">{username}</div>
            <button
              onClick={handleLogout}
              className="flex items-center w-full px-4 py-2 text-sm text-gray-300 hover:bg-gray-700 transition-colors"
            >
              <span className="mr-2">⬅</span>
              Logout
            </button>
          </div>
        </div>
      </header>

      {showGreeting && (
        <div className="flex-1 flex flex-col items-center justify-center p-4 bg-gradient-to-b from-gray-900 to-gray-800">
          <div className="text-center mb-6 bg-gray-800 p-8 rounded-xl shadow-2xl border border-gray-700 max-w-lg">
            <div className="flex justify-center mb-6">
              <div className="w-24 h-24 rounded-full bg-gray-700 flex items-center justify-center">
                {/* Message Circle Icon */}
                <svg
                  width="48"
                  height="48"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  className="text-white"
                >
                  <path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z"></path>
                </svg>
              </div>
            </div>
            <h2 className="text-4xl font-bold text-white mb-4 font-sans tracking-wide">Hello, {username}</h2>
            <h3 className="text-xl text-gray-300 whitespace-nowrap overflow-hidden text-ellipsis">
              I am ready to assist you with IPL related queries!
            </h3>
          </div>
        </div>
      )}

      {!showGreeting && (
        <main className="flex-1 overflow-y-auto p-4 space-y-4 bg-gray-900" onScroll={handleScroll}>
          {messages.map((msg, idx) => {
            if (msg.sender === "user") {
              return (
                <div key={idx} className="flex justify-end mb-4">
                  <div className="bg-gray-700 text-white p-3 rounded-lg max-w-[75%] md:max-w-[60%] shadow-md">
                    {msg.content}
                  </div>
                  <div className="w-8 h-8 ml-2 rounded-full bg-gray-700 flex items-center justify-center shadow-sm">
                    {/* User Icon */}
                    <svg
                      width="16"
                      height="16"
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="2"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      className="text-white"
                    >
                      <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"></path>
                      <circle cx="12" cy="7" r="4"></circle>
                    </svg>
                  </div>
                </div>
              )
            } else if (msg.isTable && Array.isArray(msg.content)) {
              const total = msg.content.length
              return (
                <div key={idx} className="flex flex-col space-y-4">
                  <div className="flex items-start">
                    <div className="w-8 h-8 mr-2 relative">
                      <div className="w-8 h-8 rounded-full bg-gray-700 flex items-center justify-center">
                        {/* Message Circle Icon */}
                        <svg
                          width="16"
                          height="16"
                          viewBox="0 0 24 24"
                          fill="none"
                          stroke="currentColor"
                          strokeWidth="2"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                          className="text-white"
                        >
                          <path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z"></path>
                        </svg>
                      </div>
                    </div>
                    <div className="flex flex-col space-y-4 max-w-[75%] md:max-w-[60%]">
                      {msg.content.map((item, i) => (
                        <Table key={i} data={item.row} filtersData={item.filters} index={i} total={total} />
                      ))}
                    </div>
                  </div>
                </div>
              )
            } else {
              return (
                <div key={idx} className="flex justify-start mb-4">
                  <div className="w-8 h-8 mr-2 relative">
                    <div className="w-8 h-8 rounded-full bg-gray-700 flex items-center justify-center">
                      {/* Message Circle Icon */}
                      <svg
                        width="16"
                        height="16"
                        viewBox="0 0 24 24"
                        fill="none"
                        stroke="currentColor"
                        strokeWidth="2"
                        strokeLinecap="round"
                        strokeLinejoin="round"
                        className="text-white"
                      >
                        <path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z"></path>
                      </svg>
                    </div>
                  </div>
                  <div className="flex flex-col items-start max-w-[75%] md:max-w-[60%]">
                    <div className="bg-gray-700 text-white p-3 rounded-lg shadow-md">{msg.content}</div>
                    {msg.suggestions && (
                      <div className="flex flex-wrap gap-2 mt-2">
                        {msg.suggestions.map((suggestion) => (
                          <button
                            key={suggestion}
                            onClick={() => getData(suggestion)}
                            disabled={isTyping}
                            className="px-3 py-1 rounded-full border border-gray-600 text-sm text-gray-200 hover:bg-gray-700 transition-colors disabled:opacity-50"
                          >
                            {suggestion}
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              )
            }
          })}

          {isTyping && (
            <div className="flex justify-start mb-2">
              <div className="w-8 h-8 mr-2 relative">
                <div className="w-8 h-8 rounded-full bg-gray-700 flex items-center justify-center">
                  {/* Message Circle Icon */}
                  <svg
                    width="16"
                    height="16"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    className="text-white"
                  >
                    <path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z"></path>
                  </svg>
                </div>
              </div>
              <div className="bg-gray-700 text-white p-3 rounded-lg shadow-md">
                <TypingIndicator />
              </div>
            </div>
          )}

          <div ref={messagesEndRef} />
        </main>
      )}

      <footer className="relative p-4 md:p-6 bg-gray-800 shadow-inner">
        {showScrollButton && !showGreeting && (
          <button
            onClick={scrollToBottom}
            className="absolute -top-12 left-1/2 transform -translate-x-1/2 z-10 flex items-center gap-2 px-4 py-2 rounded-full bg-gray-600 text-white text-sm shadow-lg hover:bg-gray-500 transition-colors"
            aria-label="Go to latest message"
          >
            <svg
              width="16"
              height="16"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              <polyline points="6 9 12 15 18 9"></polyline>
            </svg>
            Latest message
          </button>
        )}
        <div className="flex items-center gap-3 bg-gray-700 rounded-xl p-2 shadow-inner">
          <input
            type="text"
            className="flex-1 p-2 md:p-3 bg-transparent text-white placeholder-gray-400 focus:outline-none"
            placeholder="Type your message..."
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter") {
                handleSend()
              }
            }}
            ref={inputRef}
            disabled={isTyping}
          />
          <button
            onClick={handleSend}
            className={`p-2 md:p-3 rounded-full ${isTyping ? "bg-gray-500 cursor-not-allowed" : "bg-gray-600 hover:bg-gray-500"} text-white transition-colors shadow-md`}
            disabled={isTyping}
          >
            {/* Send Icon */}
            <svg
              width="20"
              height="20"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
              className="text-white"
            >
              <line x1="22" y1="2" x2="11" y2="13"></line>
              <polygon points="22 2 15 22 11 13 2 9 22 2"></polygon>
            </svg>
          </button>
        </div>
      </footer>
    </div>
  )
}

export default App
