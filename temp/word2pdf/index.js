#!/usr/bin/env node
/**
 * offficetool CLI - Word 转 PDF 客户端
 *
 * 用法：
 *   offficetool convert <input.docx> -o <output.pdf> [--host http://localhost:8877]
 */
const http = require('http');
const https = require('https');
const fs = require('fs');
const path = require('path');

const DEFAULT_HOST = 'http://localhost:8877';
const C = { reset: '\x1b[0m', green: '\x1b[32m', red: '\x1b[31m', cyan: '\x1b[36m', yellow: '\x1b[33m', bold: '\x1b[1m' };

function log(msg, color) { console.log((color ? C[color] : C.reset) + msg + C.reset); }
function error(msg) { console.error(C.red + '[ERROR] ' + msg + C.reset); }
function success(msg) { log('[OK] ' + msg, 'green'); }
function info(msg) { log('[INFO] ' + msg, 'cyan'); }
function warn(msg) { log('[WARN] ' + msg, 'yellow'); }
function step(msg) { log('  ' + msg, 'reset'); }
function spinned(msg) { process.stdout.write('\r' + C.cyan + msg + C.reset + '   '); }

// ========== HTTP 工具 ==========
function httpRequest(urlStr, options = {}) {
  return new Promise((resolve, reject) => {
    const url = new URL(urlStr);
    const mod = url.protocol === 'https:' ? https : http;
    const opts = {
      hostname: url.hostname,
      port: url.port || (url.protocol === 'https:' ? 443 : 80),
      path: url.pathname + url.search,
      method: options.method || 'GET',
      headers: options.headers || {},
      timeout: options.timeout || 30000
    };

    const req = mod.request(opts, (res) => {
      const chunks = [];
      res.on('data', c => chunks.push(c));
      res.on('end', () => {
        const buf = Buffer.concat(chunks);
        const contentType = res.headers['content-type'] || '';
        if (contentType.includes('application/pdf')) {
          resolve({ status: res.statusCode, data: buf, isPdf: true, headers: res.headers });
        } else {
          let json = null;
          try { json = JSON.parse(buf.toString()); } catch (_) { /* not json */ }
          resolve({ status: res.statusCode, data: json !== null ? json : buf.toString(), isPdf: false, headers: res.headers });
        }
      });
    });

    req.on('error', e => reject(new Error('网络错误: ' + e.message)));
    req.on('timeout', () => { req.destroy(); reject(new Error('请求超时')); });

    if (options.body) req.write(options.body);
    req.end();
  });
}

function httpPostMultipart(host, endpoint, filePath) {
  return new Promise((resolve, reject) => {
    const url = new URL(endpoint, host);
    const fileName = path.basename(filePath);
    const fileData = fs.readFileSync(filePath);
    const boundary = '----CliBoundary' + Date.now();

    let body = '';
    body += '--' + boundary + '\r\n';
    body += 'Content-Disposition: form-data; name="file"; filename="' + fileName + '"\r\n';
    body += 'Content-Type: application/octet-stream\r\n\r\n';

    const bodyStart = Buffer.from(body, 'utf8');
    const bodyEnd = Buffer.from('\r\n--' + boundary + '--\r\n', 'utf8');
    const bodyBuffer = Buffer.concat([bodyStart, fileData, bodyEnd]);

    const opts = {
      hostname: url.hostname,
      port: url.port || (url.protocol === 'https:' ? 443 : 80),
      path: url.pathname,
      method: 'POST',
      headers: {
        'Content-Type': 'multipart/form-data; boundary=' + boundary,
        'Content-Length': bodyBuffer.length
      },
      timeout: 180000
    };

    const mod = url.protocol === 'https:' ? https : http;
    const req = mod.request(opts, (res) => {
      const chunks = [];
      res.on('data', c => chunks.push(c));
      res.on('end', () => {
        const buf = Buffer.concat(chunks);
        const ct = res.headers['content-type'] || '';
        if (ct.includes('application/json')) {
          resolve({ status: res.statusCode, data: JSON.parse(buf.toString()) });
        } else {
          resolve({ status: res.statusCode, data: buf });
        }
      });
    });

    req.on('error', e => reject(new Error('网络错误: ' + e.message)));
    req.on('timeout', () => { req.destroy(); reject(new Error('上传超时')); });
    req.write(bodyBuffer);
    req.end();
  });
}

function httpGetBinary(urlStr, timeout = 300000) {
  return new Promise((resolve, reject) => {
    const url = new URL(urlStr);
    const mod = url.protocol === 'https:' ? https : http;
    const opts = {
      hostname: url.hostname,
      port: url.port || (url.protocol === 'https:' ? 443 : 80),
      path: url.pathname + url.search,
      method: 'GET',
      timeout
    };

    const req = mod.request(opts, (res) => {
      if (res.statusCode >= 400) {
        const chunks = [];
        res.on('data', c => chunks.push(c));
        res.on('end', () => {
          try { reject(new Error(JSON.parse(Buffer.concat(chunks).toString()).error || 'HTTP ' + res.statusCode)); }
          catch (_) { reject(new Error('HTTP ' + res.statusCode)); }
        });
        return;
      }
      const chunks = [];
      res.on('data', c => chunks.push(c));
      res.on('end', () => resolve({ status: res.statusCode, data: Buffer.concat(chunks) }));
    });

    req.on('error', e => reject(new Error('网络错误: ' + e.message)));
    req.on('timeout', () => { req.destroy(); reject(new Error('下载超时')); });
    req.end();
  });
}

// ========== 命令 ==========

/**
 * convert - 提交文件、轮询状态、下载 PDF
 */
async function cmdConvert(host, inputPath, outputArg) {
  const inputFull = path.resolve(inputPath);

  // 检查输入文件
  step(C.bold + '检查输入文件');
  if (!fs.existsSync(inputFull)) {
    error('文件不存在: ' + inputFull);
    process.exit(1);
  }
  const stat = fs.statSync(inputFull);
  const ext = path.extname(inputFull).toLowerCase();
  if (ext !== '.docx' && ext !== '.doc') {
    error('只支持 .docx 或 .doc 文件');
    process.exit(1);
  }
  log('  ' + inputFull + '  (' + Math.round(stat.size / 1024) + ' KB)');

  // 确定输出路径
  step(C.bold + '确定输出路径');
  const isOutputFile = path.extname(outputArg).toLowerCase() === '.pdf';
  const outputFull = isOutputFile
    ? path.resolve(outputArg)
    : path.resolve(outputArg, path.basename(inputFull, ext) + '.pdf');
  const outDir = path.dirname(outputFull);

  if (!fs.existsSync(outDir)) {
    fs.mkdirSync(outDir, { recursive: true });
    log('  创建目录: ' + outDir);
  }
  log('  ' + outputFull);
  log('  服务: ' + host);

  // ===== 异步队列模式（本地 + 远程通用）=====
  // POST /api/submit → poll /api/status/:taskId → GET /api/result/:taskId
  step(C.bold + '提交任务');
  spinned('  上传中...');
  try {
    const res = await httpPostMultipart(host, '/api/submit', inputFull);
    if (res.status !== 200 || res.data.error) {
      throw new Error(res.data.error || '提交失败 HTTP ' + res.status);
    }
    const taskId = res.data.taskId;
    process.stdout.write('\r' + C.green + '  任务已提交: ' + taskId + C.reset + '\n');
    log('  原始文件: ' + path.basename(inputFull));

    // 步骤2：轮询状态
    step(C.bold + '等待转换完成');
    let status = 'queued';
    let attempt = 0;
    while (status !== 'done' && status !== 'error') {
      await sleep(2000);
      attempt++;
      spinned('  状态: ' + status + ' (已等待 ' + (attempt * 2) + 's)...');
      try {
        const s = await httpRequest(host + '/api/status/' + taskId);
        if (s.status === 404) { throw new Error('任务丢失，请重试'); }
        status = (s.data && s.data.status) ? s.data.status : status;
        if (status === 'error') throw new Error((s.data && s.data.error) || '转换失败');
      } catch (e) {
        if (e.message.includes('任务丢失')) throw e;
        warn(' 查询状态失败: ' + e.message + '，重试中...');
        await sleep(1000);
      }
    }
    process.stdout.write('\r' + C.green + '  状态: ' + status + C.reset + '\n');
    if (status === 'error') throw new Error('转换失败');

    // 步骤3：下载 PDF
    step(C.bold + '下载 PDF');
    spinned('  下载中...');
    const pdfRes = await httpGetBinary(host + '/api/result/' + taskId, 300000);
    fs.writeFileSync(outputFull, pdfRes.data);
    const pdfStat = fs.statSync(outputFull);

    console.log('\r' + C.green + '  ✅ 转换成功!' + C.reset + '\n');
    success('文件: ' + outputFull);
    success('大小: ' + Math.round(pdfStat.size / 1024) + ' KB');
  } catch (e) {
    process.stdout.write('\n');
    error('失败: ' + e.message);
    process.exit(1);
  }
}

function sleep(ms) { return new Promise(r => setTimeout(r, ms)); }

// ========== 参数解析 ==========
function parseArgs(args) {
  const r = { host: DEFAULT_HOST, command: null, inputPath: null, outputArg: null };
  for (let i = 0; i < args.length; i++) {
    const a = args[i];
    if (a === 'convert' || a === 'c') {
      r.command = 'convert';
      if (args[i + 1] && !args[i + 1].startsWith('-')) r.inputPath = args[++i];
    } else if (a === '-o') {
      r.outputArg = args[++i];
    } else if (a.startsWith('-o') && a.length > 2) {
      r.outputArg = a.slice(2);
    } else if (a === '--host') {
      r.host = args[++i];
    } else if (a === '--help' || a === '-h') {
      r.command = 'help';
    } else if (r.command === null && !a.startsWith('-')) {
      r.command = 'convert';
      r.inputPath = a;
    }
  }
  return r;
}

function printHelp() {
  console.log('\n' + C.cyan + C.bold + 'offficetool CLI' + C.reset + ' — Word 转 PDF 客户端');
  console.log('');
  console.log('用法:');
  console.log('  ' + C.green + 'offficetool convert <input.docx> -o <output.pdf>' + C.reset);
  console.log('  ' + C.green + 'offficetool convert <input.docx> -o <outputDir/>' + C.reset);
  console.log('');
  console.log('参数:');
  console.log('  ' + C.yellow + 'convert' + C.reset + '            提交 Word 文件并等待转换完成（默认命令）');
  console.log('  ' + C.yellow + '<input>' + C.reset + '             Word 文件路径（.docx 或 .doc）');
  console.log('  ' + C.yellow + '-o <path>' + C.reset + '           输出路径（文件或目录）');
  console.log('  ' + C.yellow + '--host <url>' + C.reset + '         API 服务地址（默认: ' + DEFAULT_HOST + '）');
  console.log('  ' + C.yellow + '--help, -h' + C.reset + '           显示帮助');
  console.log('');
  console.log('示例:');
  console.log('  ' + C.reset + 'offficetool report.docx -o ./pdf_output');
  console.log('  offficetool report.docx -o ./report.pdf');
  console.log('  offficetool report.docx -o ./out.pdf --host http://convert.example.com');
  console.log('');
}

// ========== 主入口 ==========
async function main() {
  const args = process.argv.slice(2);
  const opts = parseArgs(args);

  if (args.length === 0 || opts.command === 'help') { printHelp(); return; }

  if (opts.command === 'convert') {
    if (!opts.inputPath) {
      error('缺少输入文件路径。用法: offficetool <input.docx> -o <output> [--host url]');
      printHelp();
      process.exit(1);
    }
    if (!opts.outputArg) {
      error('缺少输出路径。用法: offficetool <input.docx> -o <output> [--host url]');
      printHelp();
      process.exit(1);
    }
    await cmdConvert(opts.host, opts.inputPath, opts.outputArg);
  }
}

main().catch(e => { error('Fatal: ' + e.message); process.exit(1); });
