-- 法制史 RAG 存储层（v2：繁体底本 + 条次内嵌 + 页码 + 校勘记）
-- 底本：国学导航转录《故唐律疏議》，据刘俊文点校本系统
-- 引用规范依据：
--   ①《法学引注手册》第8条：正文夹注只标「书名·篇名」，圆括号括注
--   ②《政法论坛》注释体例（古籍条）：（朝代）作者：《书名》卷次《篇名》，点校者，
--      出版社年份，第X页；并明言「不采取《书名·篇名》的脚注形式，一律标明页码」
-- 故 bibliographic 字段必须齐备：work / juan / pian / collator / edition / page

PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS passage;
DROP TABLE IF EXISTS passage_fts;
DROP TABLE IF EXISTS collation_note;
DROP TABLE IF EXISTS tiao_check;

CREATE TABLE passage (
  id           TEXT PRIMARY KEY,          -- book|juan|tiao|seq
  book_id      TEXT NOT NULL,
  work         TEXT NOT NULL,             -- 故唐律疏議
  collator     TEXT,                      -- 点校者（刘俊文）
  edition      TEXT NOT NULL,             -- 版本，引用三要素之一
  dynasty      TEXT NOT NULL,             -- 硬过滤
  period       TEXT,
  juan         TEXT NOT NULL,             -- 卷次
  pian         TEXT,                      -- 篇目（名例）
  tiao_no      INTEGER,                   -- 总条次，取自文本内嵌全角数字
  tiao_label   TEXT,                      -- 条名提示（取律文首句前 12 字）
  layer        TEXT NOT NULL              -- 正文层次
               CHECK (layer IN ('律文','注','疏议','问答','其他')),
  parent_id    TEXT REFERENCES passage(id),
  seq          INTEGER NOT NULL,
  page         INTEGER,                   -- 页码，古籍脚注必填

  text_cite    TEXT NOT NULL,             -- 引用字形（繁体，原样照录）
  glyph_status TEXT NOT NULL DEFAULT 'transcription'
               CHECK (glyph_status IN ('pending','platform_simplified','transcription','verified_blockprint')),
  text_norm    TEXT NOT NULL,             -- 检索用，去标点
  verified     INTEGER NOT NULL DEFAULT 0 -- 是否已与纸本逐字核过
);

CREATE INDEX idx_passage_tiao ON passage(book_id, juan, tiao_no);
CREATE INDEX idx_passage_parent ON passage(parent_id);
CREATE INDEX idx_passage_dyn ON passage(dynasty);

CREATE VIRTUAL TABLE passage_fts USING fts5(
  text_norm, content='passage', content_rowid='rowid', tokenize='trigram'
);

-- 校勘记：〔一〕〔二〕… 的改字依据。改字必须标〔〕，此表即其依据来源
CREATE TABLE collation_note (
  book_id TEXT NOT NULL,
  juan    TEXT NOT NULL,
  marker  TEXT NOT NULL,       -- 〔一〕
  text    TEXT NOT NULL,
  PRIMARY KEY (book_id, juan, marker)
);

-- 卷首自称条数 vs 实切条数
CREATE TABLE tiao_check (
  book_id   TEXT NOT NULL,
  juan      TEXT NOT NULL,
  pian      TEXT,
  declared  INTEGER,
  extracted INTEGER,
  ok        INTEGER,
  PRIMARY KEY (book_id, juan)
);
