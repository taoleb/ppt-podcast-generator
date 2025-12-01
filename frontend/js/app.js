/**
 * PPT双人播客视频生成器 - 前端应用
 * 
 * 功能模块:
 * 1. 文件上传(PPT/PDF/音频)
 * 2. 对话脚本编辑
 * 3. 语音选择
 * 4. 视频生成与下载
 */

// ==================== 配置 ====================
const API_BASE_URL = 'http://localhost:8001';

// ==================== 状态管理 ====================
const state = {
    sessionId: null,
    currentStep: 1,
    slideImages: [],
    pageScripts: [],
    fullScript: null,
    voiceS1: null,
    voiceS2: null,
    presetVoices: [],
    videoUrl: null
};

// ==================== DOM元素 ====================
const elements = {
    // 步骤区域
    steps: document.querySelectorAll('.step'),
    stepSections: {
        1: document.getElementById('step-1'),
        2: document.getElementById('step-2'),
        3: document.getElementById('step-3'),
        4: document.getElementById('step-4')
    },
    
    // 上传相关
    pptUploadArea: document.getElementById('ppt-upload-area'),
    pptInput: document.getElementById('ppt-input'),
    uploadProgress: document.getElementById('upload-progress'),
    slidesPreview: document.getElementById('slides-preview'),
    slidesGrid: document.getElementById('slides-grid'),
    slideCount: document.getElementById('slide-count'),
    audioUploadSection: document.getElementById('audio-upload-section'),
    audioS1Input: document.getElementById('audio-s1-input'),
    audioS2Input: document.getElementById('audio-s2-input'),
    audioS1Status: document.getElementById('audio-s1-status'),
    audioS2Status: document.getElementById('audio-s2-status'),
    
    // 脚本相关
    topicInput: document.getElementById('topic-input'),
    styleSelect: document.getElementById('style-select'),
    hostRoleInput: document.getElementById('host-role-input'),
    guestRoleInput: document.getElementById('guest-role-input'),
    scriptEditor: document.getElementById('script-editor'),
    scriptPages: document.getElementById('script-pages'),
    estimatedDuration: document.getElementById('estimated-duration'),
    
    // 语音相关
    voiceOptionsS1: document.getElementById('voice-options-s1'),
    voiceOptionsS2: document.getElementById('voice-options-s2'),
    selectedVoiceS1: document.getElementById('selected-voice-s1'),
    selectedVoiceS2: document.getElementById('selected-voice-s2'),
    
    // 视频生成相关
    transitionDuration: document.getElementById('transition-duration'),
    generationProgress: document.getElementById('generation-progress'),
    generationResult: document.getElementById('generation-result'),
    progressRingFill: document.getElementById('progress-ring-fill'),
    progressPercent: document.getElementById('progress-percent'),
    progressStatusText: document.getElementById('progress-status-text'),
    videoPlayer: document.getElementById('video-player'),
    resultDuration: document.getElementById('result-duration'),
    resultResolution: document.getElementById('result-resolution'),
    
    // 按钮
    btnToStep2: document.getElementById('btn-to-step-2'),
    btnToStep3: document.getElementById('btn-to-step-3'),
    btnToStep4: document.getElementById('btn-to-step-4'),
    btnBackTo1: document.getElementById('btn-back-to-1'),
    btnBackTo2: document.getElementById('btn-back-to-2'),
    btnBackTo3: document.getElementById('btn-back-to-3'),
    btnGenerateScript: document.getElementById('btn-generate-script'),
    btnGenerateVideo: document.getElementById('btn-generate-video'),
    btnDownloadVideo: document.getElementById('btn-download-video'),
    btnNewProject: document.getElementById('btn-new-project'),
    btnExpandAll: document.getElementById('btn-expand-all'),
    btnCollapseAll: document.getElementById('btn-collapse-all'),
    
    // Toast容器
    toastContainer: document.getElementById('toast-container')
};

// ==================== 工具函数 ====================

/**
 * 显示Toast通知
 * @param {string} message - 通知内容
 * @param {string} type - 通知类型(success/error/warning/info)
 * @param {number} duration - 显示时长(毫秒)
 */
function showToast(message, type = 'info', duration = 3000) {
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.textContent = message;
    
    elements.toastContainer.appendChild(toast);
    
    setTimeout(() => {
        toast.style.opacity = '0';
        toast.style.transform = 'translateX(100%)';
        setTimeout(() => toast.remove(), 300);
    }, duration);
}

/**
 * 发送API请求
 * @param {string} endpoint - API端点
 * @param {object} options - fetch选项
 * @returns {Promise<object>} 响应数据
 */
async function apiRequest(endpoint, options = {}) {
    const url = `${API_BASE_URL}${endpoint}`;
    
    try {
        const response = await fetch(url, {
            ...options,
            headers: {
                ...options.headers
            }
        });
        
        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || '请求失败');
        }
        
        return await response.json();
    } catch (error) {
        console.error('API请求错误:', error);
        throw error;
    }
}

/**
 * 切换到指定步骤
 * @param {number} stepNum - 步骤编号(1-4)
 */
function goToStep(stepNum) {
    // 更新状态
    state.currentStep = stepNum;
    
    // 更新进度指示器
    elements.steps.forEach((step, index) => {
        const num = index + 1;
        step.classList.remove('active', 'completed');
        if (num < stepNum) {
            step.classList.add('completed');
        } else if (num === stepNum) {
            step.classList.add('active');
        }
    });
    
    // 显示对应的区块
    Object.entries(elements.stepSections).forEach(([num, section]) => {
        section.style.display = parseInt(num) === stepNum ? 'block' : 'none';
    });
    
    // 滚动到顶部
    window.scrollTo({ top: 0, behavior: 'smooth' });
}

/**
 * 格式化对话脚本为HTML预览
 * @param {string} script - 原始脚本
 * @returns {string} HTML格式的预览
 */
function formatScriptPreview(script) {
    if (!script) return '';
    
    // 解析[S1]和[S2]标记
    const parts = script.split(/(\[S[12]\])/g).filter(Boolean);
    let html = '';
    let currentSpeaker = '';
    
    for (const part of parts) {
        if (part === '[S1]') {
            currentSpeaker = 's1';
        } else if (part === '[S2]') {
            currentSpeaker = 's2';
        } else if (part.trim()) {
            const speakerLabel = currentSpeaker === 's1' ? '主持人' : '嘉宾';
            html += `<div class="dialogue-${currentSpeaker}"><strong>[${speakerLabel}]</strong> ${part.trim()}</div>`;
        }
    }
    
    return html;
}

// ==================== 会话管理 ====================

/**
 * 创建新会话
 */
async function createSession() {
    try {
        const data = await apiRequest('/api/session/create', { method: 'POST' });
        state.sessionId = data.session_id;
        console.log('会话已创建:', state.sessionId);
        return data.session_id;
    } catch (error) {
        showToast('创建会话失败: ' + error.message, 'error');
        throw error;
    }
}

// ==================== 文件上传 ====================

/**
 * 初始化PPT上传功能
 */
function initPPTUpload() {
    const area = elements.pptUploadArea;
    const input = elements.pptInput;
    
    // 点击上传
    area.addEventListener('click', () => input.click());
    
    // 文件选择
    input.addEventListener('change', (e) => {
        if (e.target.files.length > 0) {
            handlePPTUpload(e.target.files[0]);
        }
    });
    
    // 拖拽上传
    area.addEventListener('dragover', (e) => {
        e.preventDefault();
        area.classList.add('dragover');
    });
    
    area.addEventListener('dragleave', () => {
        area.classList.remove('dragover');
    });
    
    area.addEventListener('drop', (e) => {
        e.preventDefault();
        area.classList.remove('dragover');
        
        const files = e.dataTransfer.files;
        if (files.length > 0) {
            handlePPTUpload(files[0]);
        }
    });
}

/**
 * 处理PPT上传
 * @param {File} file - 上传的文件
 */
async function handlePPTUpload(file) {
    // 验证文件类型
    const validTypes = ['application/vnd.openxmlformats-officedocument.presentationml.presentation', 'application/pdf'];
    const validExts = ['.pptx', '.pdf'];
    
    const ext = file.name.toLowerCase().slice(file.name.lastIndexOf('.'));
    if (!validExts.includes(ext)) {
        showToast('请上传 .pptx 或 .pdf 文件', 'error');
        return;
    }
    
    // 确保有会话
    if (!state.sessionId) {
        await createSession();
    }
    
    // 显示上传进度
    elements.pptUploadArea.classList.add('uploading');
    const progressFill = elements.uploadProgress.querySelector('.progress-fill');
    const progressText = elements.uploadProgress.querySelector('.progress-text');
    
    try {
        // 创建FormData
        const formData = new FormData();
        formData.append('file', file);
        formData.append('session_id', state.sessionId);
        
        // 模拟上传进度
        let progress = 0;
        const progressInterval = setInterval(() => {
            progress = Math.min(progress + 10, 90);
            progressFill.style.width = `${progress}%`;
            progressText.textContent = `上传中... ${progress}%`;
        }, 200);
        
        // 上传文件
        const response = await fetch(`${API_BASE_URL}/api/upload/ppt`, {
            method: 'POST',
            body: formData
        });
        
        clearInterval(progressInterval);
        
        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || '上传失败');
        }
        
        const data = await response.json();
        
        // 完成上传
        progressFill.style.width = '100%';
        progressText.textContent = '转换完成!';
        
        // 保存幻灯片信息
        state.slideImages = data.slide_images;
        
        // 显示预览
        showSlidesPreview(data.slide_images);
        
        // 显示音频上传区域
        elements.audioUploadSection.style.display = 'block';
        
        // 启用下一步按钮
        elements.btnToStep2.disabled = false;
        
        showToast(`成功上传 ${data.slide_count} 页幻灯片`, 'success');
        
    } catch (error) {
        showToast('上传失败: ' + error.message, 'error');
    } finally {
        setTimeout(() => {
            elements.pptUploadArea.classList.remove('uploading');
        }, 500);
    }
}

/**
 * 显示幻灯片预览
 * @param {string[]} images - 图片URL列表
 */
function showSlidesPreview(images) {
    elements.slidesPreview.style.display = 'block';
    elements.slideCount.textContent = images.length;
    
    elements.slidesGrid.innerHTML = images.map((img, index) => `
        <div class="slide-thumb">
            <img src="${API_BASE_URL}${img}" alt="幻灯片 ${index + 1}">
            <span class="slide-number">${index + 1}</span>
        </div>
    `).join('');
}

/**
 * 初始化音频上传功能
 */
function initAudioUpload() {
    // S1音频上传
    const s1Dropzone = document.getElementById('audio-s1-dropzone');
    s1Dropzone.addEventListener('click', () => elements.audioS1Input.click());
    elements.audioS1Input.addEventListener('change', (e) => {
        if (e.target.files.length > 0) {
            handleAudioUpload(e.target.files[0], 's1');
        }
    });
    
    // S2音频上传
    const s2Dropzone = document.getElementById('audio-s2-dropzone');
    s2Dropzone.addEventListener('click', () => elements.audioS2Input.click());
    elements.audioS2Input.addEventListener('change', (e) => {
        if (e.target.files.length > 0) {
            handleAudioUpload(e.target.files[0], 's2');
        }
    });
}

/**
 * 处理音频上传
 * @param {File} file - 音频文件
 * @param {string} speaker - 说话人(s1/s2)
 */
async function handleAudioUpload(file, speaker) {
    const statusEl = speaker === 's1' ? elements.audioS1Status : elements.audioS2Status;
    const textEl = document.getElementById(`audio-${speaker}-text`);
    statusEl.textContent = '上传中...';
    
    try {
        const formData = new FormData();
        formData.append('file', file);
        formData.append('session_id', state.sessionId);
        formData.append('speaker', speaker);
        
        // 添加参考文本（如果有）
        const referenceText = textEl ? textEl.value.trim() : '';
        if (referenceText) {
            formData.append('reference_text', referenceText);
        }
        
        const response = await fetch(`${API_BASE_URL}/api/upload/audio`, {
            method: 'POST',
            body: formData
        });
        
        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || '上传失败');
        }
        
        const data = await response.json();
        
        // 保存语音ID
        if (speaker === 's1') {
            state.voiceS1 = data.voice_id;
        } else {
            state.voiceS2 = data.voice_id;
        }
        
        statusEl.textContent = `✓ 已上传: ${file.name}`;
        showToast(`${speaker.toUpperCase()} 参考音频上传成功`, 'success');
        
    } catch (error) {
        statusEl.textContent = `✗ 上传失败`;
        showToast('音频上传失败: ' + error.message, 'error');
    }
}

// ==================== 脚本生成 ====================

/**
 * 生成对话脚本
 */
async function generateScript() {
    elements.btnGenerateScript.disabled = true;
    elements.btnGenerateScript.innerHTML = `
        <div class="spinner"></div>
        AI正在生成脚本...
    `;
    
    try {
        const data = await apiRequest('/api/script/generate', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                session_id: state.sessionId,
                topic: elements.topicInput.value || null,
                style: elements.styleSelect.value,
                host_role: elements.hostRoleInput.value,
                guest_role: elements.guestRoleInput.value
            })
        });
        
        // 保存脚本
        state.pageScripts = data.page_scripts;
        state.fullScript = data.full_script;
        
        // 显示脚本编辑器
        showScriptEditor(data.page_scripts, data.metadata);
        
        // 启用下一步按钮
        elements.btnToStep3.disabled = false;
        
        showToast('脚本生成成功!', 'success');
        
    } catch (error) {
        showToast('脚本生成失败: ' + error.message, 'error');
    } finally {
        elements.btnGenerateScript.disabled = false;
        elements.btnGenerateScript.innerHTML = `
            <svg viewBox="0 0 24 24" fill="none" class="btn-icon">
                <path d="M12 2v4M12 18v4M4.93 4.93l2.83 2.83M16.24 16.24l2.83 2.83M2 12h4M18 12h4M4.93 19.07l2.83-2.83M16.24 7.76l2.83-2.83" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
            </svg>
            AI生成对话脚本
        `;
    }
}

/**
 * 显示脚本编辑器
 * @param {object[]} pageScripts - 每页脚本数据
 * @param {object} metadata - 元数据
 */
function showScriptEditor(pageScripts, metadata) {
    elements.scriptEditor.style.display = 'block';
    elements.estimatedDuration.textContent = metadata.estimated_duration_formatted;
    
    elements.scriptPages.innerHTML = pageScripts.map((page, index) => `
        <div class="script-page" data-page="${page.page_num}">
            <div class="page-header">
                <span class="page-title">
                    <span>📄</span>
                    第 ${page.page_num} 页
                </span>
                <svg class="page-toggle" viewBox="0 0 24 24" fill="none">
                    <path d="M6 9l6 6 6-6" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
                </svg>
            </div>
            <div class="page-content">
                <div class="page-thumbnail">
                    <img src="${API_BASE_URL}${state.slideImages[index]}" alt="幻灯片 ${page.page_num}">
                </div>
                <div class="page-script">
                    <textarea class="script-textarea" data-page="${page.page_num}">${page.script}</textarea>
                    <div class="script-preview">${formatScriptPreview(page.script)}</div>
                </div>
            </div>
        </div>
    `).join('');
    
    // 绑定折叠事件
    document.querySelectorAll('.page-header').forEach(header => {
        header.addEventListener('click', () => {
            header.parentElement.classList.toggle('collapsed');
        });
    });
    
    // 绑定脚本编辑事件
    document.querySelectorAll('.script-textarea').forEach(textarea => {
        textarea.addEventListener('input', (e) => {
            const pageNum = parseInt(e.target.dataset.page);
            const newScript = e.target.value;
            
            // 更新状态
            const page = state.pageScripts.find(p => p.page_num === pageNum);
            if (page) {
                page.script = newScript;
            }
            
            // 更新预览
            const preview = e.target.nextElementSibling;
            preview.innerHTML = formatScriptPreview(newScript);
        });
    });
}

// ==================== 语音选择 ====================

/**
 * 加载预设语音列表
 */
async function loadPresetVoices() {
    try {
        const data = await apiRequest('/api/voices/preset');
        state.presetVoices = data.voices;
        
        // 渲染语音选项
        renderVoiceOptions('s1', data.voices);
        renderVoiceOptions('s2', data.voices);
        
    } catch (error) {
        // 如果获取失败，显示默认选项
        const defaultVoices = [
            { voice_id: 'default_male', name: '默认男声', gender: 'male' },
            { voice_id: 'default_female', name: '默认女声', gender: 'female' }
        ];
        state.presetVoices = defaultVoices;
        renderVoiceOptions('s1', defaultVoices);
        renderVoiceOptions('s2', defaultVoices);
    }
}

/**
 * 渲染语音选项
 * @param {string} speaker - 说话人(s1/s2)
 * @param {object[]} voices - 语音列表
 */
function renderVoiceOptions(speaker, voices) {
    const container = speaker === 's1' ? elements.voiceOptionsS1 : elements.voiceOptionsS2;
    
    // 检查是否有克隆语音
    const clonedVoice = speaker === 's1' ? state.voiceS1 : state.voiceS2;
    
    let html = '';
    
    // 如果有克隆语音，显示在最前面
    if (clonedVoice) {
        html += `
            <label class="voice-option selected" data-voice="${clonedVoice}">
                <input type="radio" name="voice-${speaker}" value="${clonedVoice}" checked>
                <span class="voice-name">🎙️ 克隆语音</span>
            </label>
        `;
    }
    
    // 预设语音
    voices.forEach((voice, index) => {
        const isSelected = !clonedVoice && index === 0;
        html += `
            <label class="voice-option ${isSelected ? 'selected' : ''}" data-voice="${voice.voice_id}">
                <input type="radio" name="voice-${speaker}" value="${voice.voice_id}" ${isSelected ? 'checked' : ''}>
                <span class="voice-name">${voice.name}</span>
                ${voice.preview_url ? `<button class="voice-preview-btn" data-url="${voice.preview_url}">试听</button>` : ''}
            </label>
        `;
    });
    
    container.innerHTML = html;
    
    // 绑定选择事件
    container.querySelectorAll('.voice-option').forEach(option => {
        option.addEventListener('click', (e) => {
            if (e.target.classList.contains('voice-preview-btn')) return;
            
            // 更新选中状态
            container.querySelectorAll('.voice-option').forEach(o => o.classList.remove('selected'));
            option.classList.add('selected');
            
            // 更新状态
            const voiceId = option.dataset.voice;
            if (speaker === 's1') {
                state.voiceS1 = voiceId;
                elements.selectedVoiceS1.querySelector('.selected-name').textContent = 
                    option.querySelector('.voice-name').textContent;
            } else {
                state.voiceS2 = voiceId;
                elements.selectedVoiceS2.querySelector('.selected-name').textContent = 
                    option.querySelector('.voice-name').textContent;
            }
            
            // 检查是否可以进入下一步
            checkVoiceSelection();
        });
    });
    
    // 绑定试听事件
    container.querySelectorAll('.voice-preview-btn').forEach(btn => {
        btn.addEventListener('click', (e) => {
            e.stopPropagation();
            const url = btn.dataset.url;
            if (url) {
                const audio = new Audio(url);
                audio.play();
            }
        });
    });
    
    // 初始化选中状态
    const firstSelected = container.querySelector('.voice-option.selected');
    if (firstSelected) {
        const voiceId = firstSelected.dataset.voice;
        const voiceName = firstSelected.querySelector('.voice-name').textContent;
        
        if (speaker === 's1') {
            state.voiceS1 = state.voiceS1 || voiceId;
            elements.selectedVoiceS1.querySelector('.selected-name').textContent = voiceName;
        } else {
            state.voiceS2 = state.voiceS2 || voiceId;
            elements.selectedVoiceS2.querySelector('.selected-name').textContent = voiceName;
        }
    }
}

/**
 * 检查语音选择是否完成
 */
function checkVoiceSelection() {
    elements.btnToStep4.disabled = !(state.voiceS1 && state.voiceS2);
}

// ==================== 视频生成 ====================

/**
 * 生成视频
 */
async function generateVideo() {
    // 隐藏按钮，显示进度
    elements.btnGenerateVideo.style.display = 'none';
    elements.generationProgress.style.display = 'flex';
    elements.generationResult.style.display = 'none';
    
    try {
        // 第一步：合成语音
        updateProgress(0, '正在合成语音...');
        document.getElementById('status-tts').classList.add('active');
        
        const ttsResponse = await apiRequest('/api/tts/synthesize', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                session_id: state.sessionId,
                voice_s1: state.voiceS1,
                voice_s2: state.voiceS2,
                mode: 'preset'
            })
        });
        
        updateProgress(50, '语音合成完成，正在生成视频...');
        document.getElementById('status-tts').classList.remove('active');
        document.getElementById('status-tts').classList.add('completed');
        document.getElementById('status-video').classList.add('active');
        
        // 第二步：生成视频
        const videoResponse = await apiRequest('/api/video/generate', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                session_id: state.sessionId,
                transition_duration: parseFloat(elements.transitionDuration.value)
            })
        });
        
        updateProgress(100, '视频生成完成!');
        document.getElementById('status-video').classList.remove('active');
        document.getElementById('status-video').classList.add('completed');
        
        // 保存视频URL
        state.videoUrl = `${API_BASE_URL}${videoResponse.video_url}`;
        
        // 显示结果
        setTimeout(() => {
            showVideoResult(videoResponse);
        }, 500);
        
    } catch (error) {
        showToast('生成失败: ' + error.message, 'error');
        elements.btnGenerateVideo.style.display = 'inline-flex';
        elements.generationProgress.style.display = 'none';
    }
}

/**
 * 更新生成进度
 * @param {number} percent - 进度百分比
 * @param {string} status - 状态文本
 */
function updateProgress(percent, status) {
    // 更新圆环进度
    const circumference = 2 * Math.PI * 45;
    const offset = circumference - (percent / 100) * circumference;
    elements.progressRingFill.style.strokeDashoffset = offset;
    
    // 更新百分比文字
    elements.progressPercent.textContent = `${percent}%`;
    
    // 更新状态文字
    elements.progressStatusText.textContent = status;
}

/**
 * 显示视频结果
 * @param {object} result - 视频生成结果
 */
function showVideoResult(result) {
    elements.generationProgress.style.display = 'none';
    elements.generationResult.style.display = 'block';
    
    // 设置视频播放器
    elements.videoPlayer.src = state.videoUrl;
    
    // 显示视频信息
    elements.resultDuration.textContent = result.duration_formatted;
    elements.resultResolution.textContent = result.resolution;
    
    showToast('视频生成成功!', 'success');
}

/**
 * 下载视频
 */
function downloadVideo() {
    if (!state.sessionId) return;
    
    const link = document.createElement('a');
    link.href = `${API_BASE_URL}/api/video/download/${state.sessionId}`;
    link.download = `podcast_${state.sessionId}.mp4`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
}

/**
 * 开始新项目
 */
function startNewProject() {
    // 重置状态
    state.sessionId = null;
    state.currentStep = 1;
    state.slideImages = [];
    state.pageScripts = [];
    state.fullScript = null;
    state.voiceS1 = null;
    state.voiceS2 = null;
    state.videoUrl = null;
    
    // 重置UI
    elements.pptInput.value = '';
    elements.slidesPreview.style.display = 'none';
    elements.slidesGrid.innerHTML = '';
    elements.audioUploadSection.style.display = 'none';
    elements.audioS1Status.textContent = '';
    elements.audioS2Status.textContent = '';
    elements.scriptEditor.style.display = 'none';
    elements.scriptPages.innerHTML = '';
    elements.btnToStep2.disabled = true;
    elements.btnToStep3.disabled = true;
    elements.btnToStep4.disabled = true;
    elements.btnGenerateVideo.style.display = 'inline-flex';
    elements.generationProgress.style.display = 'none';
    elements.generationResult.style.display = 'none';
    
    // 返回第一步
    goToStep(1);
    
    showToast('已开始新项目', 'info');
}

// ==================== 事件绑定 ====================

function initEventListeners() {
    // 步骤导航
    elements.btnToStep2.addEventListener('click', () => goToStep(2));
    elements.btnToStep3.addEventListener('click', () => {
        goToStep(3);
        loadPresetVoices();
    });
    elements.btnToStep4.addEventListener('click', () => goToStep(4));
    elements.btnBackTo1.addEventListener('click', () => goToStep(1));
    elements.btnBackTo2.addEventListener('click', () => goToStep(2));
    elements.btnBackTo3.addEventListener('click', () => goToStep(3));
    
    // 脚本生成
    elements.btnGenerateScript.addEventListener('click', generateScript);
    
    // 展开/折叠全部
    elements.btnExpandAll.addEventListener('click', () => {
        document.querySelectorAll('.script-page').forEach(page => {
            page.classList.remove('collapsed');
        });
    });
    
    elements.btnCollapseAll.addEventListener('click', () => {
        document.querySelectorAll('.script-page').forEach(page => {
            page.classList.add('collapsed');
        });
    });
    
    // 视频生成
    elements.btnGenerateVideo.addEventListener('click', generateVideo);
    elements.btnDownloadVideo.addEventListener('click', downloadVideo);
    elements.btnNewProject.addEventListener('click', startNewProject);
}

// ==================== 初始化 ====================

document.addEventListener('DOMContentLoaded', () => {
    // 初始化上传功能
    initPPTUpload();
    initAudioUpload();
    
    // 初始化事件监听
    initEventListeners();
    
    // 创建初始会话
    createSession();
    
    console.log('PPT双人播客视频生成器已初始化');
});

