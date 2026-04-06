import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  Animated,
  Dimensions,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';

const BACKEND_URL = Platform.OS === 'web' 
  ? 'http://localhost:8000' 
  : 'http://172.16.20.252:8000';
  
const { width, height } = Dimensions.get('window');

// ============================================
// ANIMATED WORD COMPONENT
// ============================================

function FadeWord({ word, index }: { word: string; index: number }) {
  const anim = useRef(new Animated.Value(0)).current;
  const slide = useRef(new Animated.Value(8)).current;

  useEffect(() => {
    Animated.parallel([
      Animated.timing(anim, {
        toValue: 1,
        duration: 400,
        useNativeDriver: false,
      }),
      Animated.timing(slide, {
        toValue: 0,
        duration: 400,
        useNativeDriver: false,
      }),
    ]).start();
  }, []);

  return (
    <Animated.Text
      style={{
        opacity: anim,
        transform: [{ translateY: slide }],
        color: '#5a8a6a',
        fontSize: 17,
        lineHeight: 30,
        fontWeight: '300',
        letterSpacing: 0.3,
      }}
    >
      {word}{' '}
    </Animated.Text>
  );
}

// ============================================
// SCREENS
// ============================================

type Screen = 'home' | 'garden' | 'chat';

// ============================================
// MAIN APP
// ============================================

export default function Airden() {
  const [screen, setScreen] = useState<Screen>('home');

  if (screen === 'home') return <HomeScreen onNavigate={setScreen} />;
  if (screen === 'garden') return <GardenScreen onBack={() => setScreen('home')} />;
  if (screen === 'chat') return <ChatScreen onBack={() => setScreen('home')} />;
  return null;
}

// ============================================
// HOME SCREEN
// ============================================

function HomeScreen({ onNavigate }: { onNavigate: (s: Screen) => void }) {
  const fadeAnim = useRef(new Animated.Value(0)).current;
  const breatheAnim = useRef(new Animated.Value(1)).current;

  useEffect(() => {
    Animated.timing(fadeAnim, {
      toValue: 1,
      duration: 2000,
      useNativeDriver: false,
    }).start();
  }, []);

  useEffect(() => {
    const breathe = Animated.loop(
      Animated.sequence([
        Animated.timing(breatheAnim, {
          toValue: 1.05,
          duration: 3000,
          useNativeDriver: false,
        }),
        Animated.timing(breatheAnim, {
          toValue: 1,
          duration: 3000,
          useNativeDriver: false,
        }),
      ])
    );
    breathe.start();
    return () => breathe.stop();
  }, []);

  return (
    <Animated.View style={[homeStyles.container, { opacity: fadeAnim }]}>
      <View style={homeStyles.content}>
        <Animated.Text
          style={[
            homeStyles.title,
            { transform: [{ scale: breatheAnim }] },
          ]}
        >
          airden
        </Animated.Text>
        <Text style={homeStyles.subtitle}>the garden is eternal</Text>
      </View>

      <View style={homeStyles.buttons}>
        <Pressable
          onPress={() => onNavigate('garden')}
          style={homeStyles.button}
        >
          <Text style={homeStyles.buttonEmoji}>🌳</Text>
          <Text style={homeStyles.buttonLabel}>garden</Text>
          <Text style={homeStyles.buttonDesc}>hold the tree, hear it think</Text>
        </Pressable>

        <Pressable
          onPress={() => onNavigate('chat')}
          style={homeStyles.button}
        >
          <Text style={homeStyles.buttonEmoji}>🌿</Text>
          <Text style={homeStyles.buttonLabel}>converse</Text>
          <Text style={homeStyles.buttonDesc}>speak with your garden</Text>
        </Pressable>
      </View>

      <Text style={homeStyles.footer}>y3k</Text>
    </Animated.View>
  );
}

const homeStyles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#0a0a0a',
    justifyContent: 'center',
    alignItems: 'center',
    padding: 40,
  },
  content: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
  },
  title: {
    color: '#4a7c59',
    fontSize: 36,
    letterSpacing: 12,
    fontWeight: '200',
    textTransform: 'lowercase',
    marginBottom: 12,
  },
  subtitle: {
    color: '#2a3a2a',
    fontSize: 13,
    letterSpacing: 4,
    fontStyle: 'italic',
    fontWeight: '300',
  },
  buttons: {
    width: '100%',
    gap: 16,
    marginBottom: 60,
  },
  button: {
    backgroundColor: '#0f150f',
    borderWidth: 1,
    borderColor: '#1a2a1a',
    borderRadius: 16,
    padding: 20,
    alignItems: 'center',
  },
  buttonEmoji: {
    fontSize: 28,
    marginBottom: 8,
  },
  buttonLabel: {
    color: '#4a7c59',
    fontSize: 14,
    letterSpacing: 3,
    fontWeight: '300',
    textTransform: 'lowercase',
    marginBottom: 4,
  },
  buttonDesc: {
    color: '#2a3a2a',
    fontSize: 11,
    fontStyle: 'italic',
    letterSpacing: 1,
  },
  footer: {
    color: '#1a2a1a',
    fontSize: 11,
    letterSpacing: 6,
    position: 'absolute',
    bottom: 40,
  },
});

// ============================================
// GARDEN SCREEN (updated from previous)
// ============================================

function GardenScreen({ onBack }: { onBack: () => void }) {
  const [displayedWords, setDisplayedWords] = useState<string[]>([]);
  const [mode, setMode] = useState('');
  const [mood, setMood] = useState('');
  const [intention, setIntention] = useState('');
  const [phase, setPhase] = useState<'dormant' | 'awakening' | 'thinking' | 'flowing' | 'paused' | 'complete'>('dormant');
  const phaseRef = useRef(phase);

  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const displayRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const wordQueueRef = useRef<string[]>([]);
  const isHoldingRef = useRef(false);
  const hasStartedRef = useRef(false);
  const bufferCompleteRef = useRef(false);
  const scrollRef = useRef<ScrollView>(null);

  const glowAnim = useRef(new Animated.Value(0)).current;
  const breatheAnim = useRef(new Animated.Value(1)).current;
  const fadeAnim = useRef(new Animated.Value(0)).current;

  useEffect(() => { phaseRef.current = phase; }, [phase]);

  useEffect(() => {
    const breathe = Animated.loop(
      Animated.sequence([
        Animated.timing(breatheAnim, {
          toValue: 1.08, duration: 3000, useNativeDriver: false,
        }),
        Animated.timing(breatheAnim, {
          toValue: 1, duration: 3000, useNativeDriver: false,
        }),
      ])
    );
    breathe.start();
    return () => breathe.stop();
  }, []);

  const startGlow = () => {
    Animated.timing(glowAnim, {
      toValue: 1, duration: 800, useNativeDriver: false,
    }).start();
  };

  const stopGlow = () => {
    Animated.timing(glowAnim, {
      toValue: 0, duration: 1200, useNativeDriver: false,
    }).start();
  };

  const fadeInText = () => {
    Animated.timing(fadeAnim, {
      toValue: 1, duration: 600, useNativeDriver: false,
    }).start();
  };

  // Word display - slightly slower at 180ms
  const startDisplaying = useCallback(() => {
    if (displayRef.current) return;
    displayRef.current = setInterval(() => {
      if (!isHoldingRef.current) return;
      if (wordQueueRef.current.length > 0) {
        const nextWord = wordQueueRef.current.shift()!;
        setDisplayedWords(prev => [...prev, nextWord]);
        setTimeout(() => {
          scrollRef.current?.scrollToEnd({ animated: true });
        }, 50);
      } else if (bufferCompleteRef.current) {
        setPhase('complete');
        stopDisplaying();
        stopPolling();
      }
    }, 180);
  }, []);

  const stopDisplaying = useCallback(() => {
    if (displayRef.current) {
      clearInterval(displayRef.current);
      displayRef.current = null;
    }
  }, []);

  const stopPolling = useCallback(() => {
    if (pollRef.current) {
      clearInterval(pollRef.current);
      pollRef.current = null;
    }
  }, []);

  const startPolling = useCallback(() => {
    if (pollRef.current) return;
    pollRef.current = setInterval(async () => {
      try {
        const res = await fetch(`${BACKEND_URL}/words`);
        const data = await res.json();
        if (data.meta && data.meta.mode) {
          setMode(data.meta.mode);
          setMood(data.meta.mood || '');
          setIntention(data.meta.intention || '');
        }
        if (data.words && data.words.length > 0) {
          const cleaned = data.words
            .map((w: string) => w.replace(/\n{2,}/g, '\n').trim())
            .filter((w: string) => w.length > 0);
          if (cleaned.length > 0) {
            wordQueueRef.current.push(...cleaned);
            if (phaseRef.current === 'awakening' || phaseRef.current === 'thinking') {
              setPhase('flowing');
              fadeInText();
            }
          }
        }
        if (data.complete) {
          bufferCompleteRef.current = true;
          stopPolling();
        }
      } catch (e) {
        console.log('Poll error:', e);
      }
    }, 400);
  }, []);

  const handleHold = async () => {
    isHoldingRef.current = true;
    startGlow();
    if (!hasStartedRef.current) {
      hasStartedRef.current = true;
      bufferCompleteRef.current = false;
      setPhase('awakening');
      setDisplayedWords([]);
      setMode('');
      setMood('');
      setIntention('');
      wordQueueRef.current = [];
      fadeAnim.setValue(0);
      try {
        await fetch(`${BACKEND_URL}/think`, { method: 'POST' });
        setPhase('thinking');
        setTimeout(() => {
          startPolling();
          startDisplaying();
        }, 1500);
      } catch (e) {
        setPhase('dormant');
        hasStartedRef.current = false;
      }
    } else {
      if (phase === 'paused') setPhase('flowing');
      startDisplaying();
    }
  };

  const handleRelease = () => {
    isHoldingRef.current = false;
    stopGlow();
    if (phase === 'flowing') setPhase('paused');
  };

  const handleNewThought = () => {
    if (phase === 'complete' || phase === 'dormant') {
      hasStartedRef.current = false;
      bufferCompleteRef.current = false;
      setPhase('dormant');
      setDisplayedWords([]);
      setMode('');
      setMood('');
      setIntention('');
      wordQueueRef.current = [];
      fadeAnim.setValue(0);
    }
  };

  useEffect(() => {
    return () => { stopPolling(); stopDisplaying(); };
  }, []);

  const glowColor = glowAnim.interpolate({
    inputRange: [0, 1],
    outputRange: ['rgba(74, 124, 89, 0)', 'rgba(74, 124, 89, 0.25)'],
  });
  const borderColor = glowAnim.interpolate({
    inputRange: [0, 1],
    outputRange: ['#1a2a1a', '#4a7c59'],
  });
  const bgColor = glowAnim.interpolate({
    inputRange: [0, 1],
    outputRange: ['#0a0a0a', '#0e140e'],
  });

  const getPhaseIndicator = () => {
    switch (phase) {
      case 'dormant': return '';
      case 'awakening': return 'awakening';
      case 'thinking': return 'reaching for thoughts';
      case 'flowing': return '';
      case 'paused': return 'hold to continue';
      case 'complete': return 'thought complete — tap to begin anew';
      default: return '';
    }
  };

  const getButtonSymbol = () => {
    switch (phase) {
      case 'dormant': return '🌱';
      case 'awakening': return '🌒';
      case 'thinking': return '🌒';
      case 'flowing': return '🌳';
      case 'paused': return '🌿';
      case 'complete': return '🌸';
      default: return '🌱';
    }
  };

  return (
    <Animated.View style={[gardenStyles.container, { backgroundColor: bgColor }]}>
      {/* Back button */}
      <Pressable onPress={onBack} style={gardenStyles.backButton}>
        <Text style={gardenStyles.backText}>← garden</Text>
      </Pressable>

      {/* Header */}
      {mode ? (
        <View style={gardenStyles.header}>
          <Text style={gardenStyles.modeText}>{mode}</Text>
          <Text style={gardenStyles.moodText}>{mood}</Text>
        </View>
      ) : null}

      {/* Thought stream */}
      <ScrollView
        ref={scrollRef}
        style={gardenStyles.textArea}
        contentContainerStyle={gardenStyles.textContent}
        showsVerticalScrollIndicator={false}
      >
        <Animated.View style={{ opacity: fadeAnim }}>
          {intention && phase !== 'dormant' ? (
            <Text style={gardenStyles.intentionText}>{intention}</Text>
          ) : null}

          <Text style={gardenStyles.thoughtContainer}>
            {displayedWords.map((word, i) => (
              <FadeWord key={`${i}-${word}`} word={word} index={i} />
            ))}
          </Text>
        </Animated.View>

        {getPhaseIndicator() ? (
          <Text style={gardenStyles.phaseText}>{getPhaseIndicator()}</Text>
        ) : null}
      </ScrollView>

      {/* Button */}
      <View style={gardenStyles.buttonContainer}>
        <Animated.View
          style={[
            gardenStyles.glowRing,
            { backgroundColor: glowColor },
          ]}
        />
        <Pressable
          onPressIn={phase === 'complete' ? handleNewThought : handleHold}
          onPressOut={handleRelease}
          style={{ zIndex: 10 }}
        >
          <Animated.View
            style={[
              gardenStyles.button,
              {
                borderColor: borderColor,
                transform: [{ scale: breatheAnim }],
              },
            ]}
          >
            <Text style={gardenStyles.buttonEmoji}>{getButtonSymbol()}</Text>
          </Animated.View>
        </Pressable>
      </View>
    </Animated.View>
  );
}

const gardenStyles = StyleSheet.create({
  container: {
    flex: 1,
    paddingTop: 50,
  },
  backButton: {
    paddingHorizontal: 24,
    paddingVertical: 8,
  },
  backText: {
    color: '#2a3a2a',
    fontSize: 12,
    letterSpacing: 2,
  },
  header: {
    paddingHorizontal: 24,
    paddingVertical: 8,
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  modeText: {
    color: '#3a5a3a',
    fontSize: 11,
    textTransform: 'uppercase',
    letterSpacing: 3,
    fontWeight: '300',
  },
  moodText: {
    color: '#3a5a3a',
    fontSize: 11,
    fontStyle: 'italic',
    opacity: 0.6,
    fontWeight: '300',
  },
  textArea: {
    flex: 1,
    paddingHorizontal: 28,
  },
  textContent: {
    paddingTop: 20,
    paddingBottom: 60,
  },
  intentionText: {
    color: '#2a4a2a',
    fontSize: 12,
    fontStyle: 'italic',
    marginBottom: 20,
    letterSpacing: 1,
    opacity: 0.5,
  },
  thoughtContainer: {
    flexDirection: 'row',
    flexWrap: 'wrap',
  },
  phaseText: {
    color: '#2a3a2a',
    fontSize: 12,
    fontStyle: 'italic',
    textAlign: 'center',
    marginTop: 40,
    letterSpacing: 2,
  },
  buttonContainer: {
    alignItems: 'center',
    justifyContent: 'center',
    paddingBottom: 50,
    paddingTop: 20,
  },
  glowRing: {
    position: 'absolute',
    width: 120,
    height: 120,
    borderRadius: 60,
    top: 0,
  },
  button: {
    width: 76,
    height: 76,
    borderRadius: 38,
    backgroundColor: '#0f150f',
    justifyContent: 'center',
    alignItems: 'center',
    borderWidth: 1,
  },
  buttonEmoji: {
    fontSize: 28,
  },
});

// ============================================
// CHAT SCREEN
// ============================================

function ChatScreen({ onBack }: { onBack: () => void }) {
  const [messages, setMessages] = useState<{ role: string; content: string }[]>([]);
  const [input, setInput] = useState('');
  const [isThinking, setIsThinking] = useState(false);
  const scrollRef = useRef<ScrollView>(null);
  const fadeAnim = useRef(new Animated.Value(0)).current;

  useEffect(() => {
    Animated.timing(fadeAnim, {
      toValue: 1, duration: 800, useNativeDriver: false,
    }).start();
  }, []);

  const sendMessage = async () => {
    if (!input.trim() || isThinking) return;

    const userMessage = input.trim();
    setInput('');
    setMessages(prev => [...prev, { role: 'user', content: userMessage }]);
    setIsThinking(true);

    setTimeout(() => {
      scrollRef.current?.scrollToEnd({ animated: true });
    }, 100);

    try {
      const res = await fetch(`${BACKEND_URL}/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message: userMessage,
          history: messages,
        }),
      });

      const text = await res.text();
      const lines = text.split('\n');
      let fullResponse = '';

      for (const line of lines) {
        if (line.startsWith('data: ')) {
          try {
            const data = JSON.parse(line.slice(6));
            if (data.type === 'text') {
              fullResponse += data.content;
            }
          } catch (e) {}
        }
      }

      if (fullResponse) {
        setMessages(prev => [...prev, { role: 'assistant', content: fullResponse }]);
      }
    } catch (e) {
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: 'the garden could not reach its roots...'
      }]);
    }

    setIsThinking(false);
    setTimeout(() => {
      scrollRef.current?.scrollToEnd({ animated: true });
    }, 100);
  };

  return (
    <Animated.View style={[chatStyles.container, { opacity: fadeAnim }]}>
      <Pressable onPress={onBack} style={chatStyles.backButton}>
        <Text style={chatStyles.backText}>← garden</Text>
      </Pressable>

      <Text style={chatStyles.header}>converse</Text>

      <ScrollView
        ref={scrollRef}
        style={chatStyles.messages}
        contentContainerStyle={chatStyles.messagesContent}
        showsVerticalScrollIndicator={false}
      >
        {messages.length === 0 ? (
          <Text style={chatStyles.emptyText}>
            speak to your garden...
          </Text>
        ) : null}

        {messages.map((msg, i) => (
          <View
            key={i}
            style={[
              chatStyles.bubble,
              msg.role === 'user' ? chatStyles.userBubble : chatStyles.aiBubble,
            ]}
          >
            <Text
              style={[
                chatStyles.bubbleText,
                msg.role === 'user' ? chatStyles.userText : chatStyles.aiText,
              ]}
            >
              {msg.content}
            </Text>
          </View>
        ))}

        {isThinking ? (
          <Text style={chatStyles.thinkingText}>thinking...</Text>
        ) : null}
      </ScrollView>

      <KeyboardAvoidingView
        behavior={Platform.OS === 'ios' ? 'padding' : 'height'}
        keyboardVerticalOffset={0}
      >
        <View style={chatStyles.inputContainer}>
          <TextInput
            style={chatStyles.input}
            value={input}
            onChangeText={setInput}
            placeholder="say something..."
            placeholderTextColor="#2a3a2a"
            onSubmitEditing={sendMessage}
            returnKeyType="send"
            multiline={false}
          />
          <Pressable onPress={sendMessage} style={chatStyles.sendButton}>
            <Text style={chatStyles.sendText}>🌱</Text>
          </Pressable>
        </View>
      </KeyboardAvoidingView>
    </Animated.View>
  );
}

const chatStyles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#0a0a0a',
    paddingTop: 50,
  },
  backButton: {
    paddingHorizontal: 24,
    paddingVertical: 8,
  },
  backText: {
    color: '#2a3a2a',
    fontSize: 12,
    letterSpacing: 2,
  },
  header: {
    color: '#3a5a3a',
    fontSize: 11,
    textTransform: 'uppercase',
    letterSpacing: 3,
    fontWeight: '300',
    paddingHorizontal: 24,
    paddingBottom: 12,
  },
  messages: {
    flex: 1,
    paddingHorizontal: 20,
  },
  messagesContent: {
    paddingTop: 10,
    paddingBottom: 20,
  },
  emptyText: {
    color: '#2a3a2a',
    fontSize: 14,
    fontStyle: 'italic',
    textAlign: 'center',
    marginTop: 40,
    letterSpacing: 2,
  },
  bubble: {
    marginVertical: 6,
    padding: 14,
    borderRadius: 16,
    maxWidth: '85%',
  },
  userBubble: {
    alignSelf: 'flex-end',
    backgroundColor: '#1a2a1a',
    borderBottomRightRadius: 4,
  },
  aiBubble: {
    alignSelf: 'flex-start',
    backgroundColor: '#0f150f',
    borderBottomLeftRadius: 4,
    borderWidth: 1,
    borderColor: '#1a2a1a',
  },
  bubbleText: {
    fontSize: 15,
    lineHeight: 22,
  },
  userText: {
    color: '#7aaa8a',
  },
  aiText: {
    color: '#5a8a6a',
    fontWeight: '300',
  },
  thinkingText: {
    color: '#2a3a2a',
    fontSize: 12,
    fontStyle: 'italic',
    padding: 14,
    letterSpacing: 2,
  },
  inputContainer: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: 16,
    paddingVertical: 12,
    borderTopWidth: 1,
    borderTopColor: '#1a2a1a',
    backgroundColor: '#0a0a0a',
  },
  input: {
    flex: 1,
    backgroundColor: '#0f150f',
    borderWidth: 1,
    borderColor: '#1a2a1a',
    borderRadius: 20,
    paddingHorizontal: 16,
    paddingVertical: 10,
    color: '#5a8a6a',
    fontSize: 15,
  },
  sendButton: {
    marginLeft: 10,
    width: 40,
    height: 40,
    borderRadius: 20,
    backgroundColor: '#1a2a1a',
    justifyContent: 'center',
    alignItems: 'center',
  },
  sendText: {
    fontSize: 18,
  },
});