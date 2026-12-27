import { useEffect, useRef, useState, type FormEvent } from "react";
import {
  ArrowDownUp,
  ChevronLeft,
  ChevronRight,
  Download,
  ExternalLink,
  FileArchive,
  FolderOpen,
  Loader2,
  PackageCheck,
  RotateCcw,
  Search,
  ShieldCheck,
  TerminalSquare,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Separator } from "@/components/ui/separator";
import { Skeleton } from "@/components/ui/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { downloadCrackme, getConfig, getCrackme, saveSettings, searchCrackmes, selectDirectory, type Crackme, type DownloadResponse } from "@/lib/api";

const initialForm = {
  name: "",
  author: "",
  difficultyMin: "1",
  difficultyMax: "6",
  language: "any",
  arch: "any",
  platform: "any",
  sort: "date",
  order: "desc",
};

type FormState = typeof initialForm;

const languages = ["C/C++", "Assembler", "Java", "Go", "Rust", "Python", ".NET"];
const architectures = ["x86", "x86-64", "java", "ARM", "MIPS", "RISC-V", "other"];
const platforms = ["Windows", "Unix/linux etc.", "Mac OS X", "Multiplatform", "Android", "iOS"];
const sortOptions = [
  ["date", "上传日期"],
  ["difficulty", "难度"],
  ["quality", "质量"],
  ["downloads", "下载量"],
  ["solutions", "Writeups"],
  ["comments", "评论数"],
];

function FilterSelect({ label, value, onChange, options }: { label: string; value: string; onChange: (value: string) => void; options: string[] }) {
  return (
    <div className="space-y-2">
      <Label>{label}</Label>
      <Select value={value} onValueChange={onChange}>
        <SelectTrigger><SelectValue /></SelectTrigger>
        <SelectContent>
          <SelectItem value="any">不限</SelectItem>
          {options.map((option) => <SelectItem key={option} value={option}>{option}</SelectItem>)}
        </SelectContent>
      </Select>
    </div>
  );
}

function App() {
  const [form, setForm] = useState<FormState>(initialForm);
  const [items, setItems] = useState<Crackme[]>([]);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [detailOpen, setDetailOpen] = useState(false);
  const [detailLoading, setDetailLoading] = useState(false);
  const [selected, setSelected] = useState<Crackme | null>(null);
  const [downloadingId, setDownloadingId] = useState("");
  const [downloadResult, setDownloadResult] = useState<DownloadResponse | null>(null);
  const [category, setCategory] = useState("reverse");
  const [outputDir, setOutputDir] = useState("");
  const [pickingDirectory, setPickingDirectory] = useState(false);
  const settingsLoadedRef = useRef(false);
  const savedSettingsRef = useRef("outputDir\u0000category");
  const savedKey = `${outputDir}\u0000${category}`;

  const update = (field: keyof FormState, value: string) => {
    setForm((current) => ({ ...current, [field]: value }));
  };

  const runSearch = async (targetPage = 1) => {
    setLoading(true);
    setError("");
    const params = new URLSearchParams({
      name: form.name.trim(),
      author: form.author.trim(),
      "difficulty-min": form.difficultyMin,
      "difficulty-max": form.difficultyMax,
      sort_by: form.sort,
      sort_order: form.order,
      page: String(targetPage),
    });
    if (form.language !== "any") params.append("lang", form.language);
    if (form.arch !== "any") params.append("arch", form.arch);
    if (form.platform !== "any") params.append("platform", form.platform);
    try {
      const response = await searchCrackmes(params);
      setItems(response.items);
      setPage(targetPage);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "搜索失败");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void runSearch(1);
    getConfig()
      .then((config) => {
        setOutputDir(config.download_dir);
        setCategory(config.category);
        savedSettingsRef.current = `${config.download_dir}\u0000${config.category}`;
        settingsLoadedRef.current = true;
      })
      .catch((reason) => setError(reason instanceof Error ? reason.message : "读取解压设置失败"));
  }, []);

  // 解压设置变更后自动保存到服务端（防抖 600ms），刷新后仍生效
  useEffect(() => {
    if (!settingsLoadedRef.current || savedKey === savedSettingsRef.current) return;
    const timer = setTimeout(() => {
      saveSettings(outputDir, category)
        .then(() => {
          savedSettingsRef.current = savedKey;
        })
        .catch(() => {
          // 输入过程中的中间态（如非法路径）保存失败是正常的，静默即可；
          // 下载时服务端会再次记住最后使用的有效值
        });
    }, 600);
    return () => clearTimeout(timer);
  }, [savedKey, outputDir, category]);

  const submit = (event: FormEvent) => {
    event.preventDefault();
    void runSearch(1);
  };

  const reset = () => {
    setForm(initialForm);
    setError("");
  };

  const openDetail = async (id: string) => {
    setDetailOpen(true);
    setDetailLoading(true);
    setSelected(null);
    try {
      setSelected(await getCrackme(id));
    } catch (reason) {
      setDetailOpen(false);
      setError(reason instanceof Error ? reason.message : "读取详情失败");
    } finally {
      setDetailLoading(false);
    }
  };

  const chooseDirectory = async () => {
    setPickingDirectory(true);
    setError("");
    try {
      const selection = await selectDirectory();
      if (selection.path) setOutputDir(selection.path);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "选择文件夹失败");
    } finally {
      setPickingDirectory(false);
    }
  };

  const download = async (id: string) => {
    setDownloadingId(id);
    setError("");
    setDownloadResult(null);
    try {
      setDownloadResult(await downloadCrackme(id, category, outputDir));
      savedSettingsRef.current = `${outputDir}\u0000${category}`;
      setDetailOpen(false);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "下载失败");
    } finally {
      setDownloadingId("");
    }
  };

  return (
    <div className="min-h-screen">
      <header className="border-b bg-card">
        <div className="container flex h-16 max-w-7xl items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary"><TerminalSquare className="h-5 w-5" /></div>
            <div>
              <div className="font-semibold tracking-tight">crackmes.one</div>
              <div className="text-xs text-muted-foreground">题库浏览器</div>
            </div>
          </div>
          <Button variant="ghost" size="sm" asChild>
            <a href="https://crackmes.one/" target="_blank" rel="noreferrer">访问原站 <ExternalLink /></a>
          </Button>
        </div>
      </header>

      <main className="container max-w-7xl space-y-6 py-8">
        <section className="space-y-2">
          <Badge variant="secondary" className="mb-2">REVERSE ENGINEERING PLAYGROUND</Badge>
          <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">找到你的下一道 Crackme</h1>
          <p className="max-w-2xl text-muted-foreground">搜索题目、阅读说明，下载后自动使用 crackmes.one 解压。所有分析都应在隔离环境中进行。</p>
        </section>

        <Card>
          <CardHeader className="pb-4">
            <CardTitle className="flex items-center gap-2 text-lg"><FolderOpen className="h-5 w-5" /> 解压设置</CardTitle>
            <CardDescription>选择保存的最大目录，再自动拼接分类和下载日期。</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="grid gap-4 md:grid-cols-[minmax(0,1fr)_240px]">
              <div className="space-y-2">
                <Label htmlFor="output-dir">解压根目录</Label>
                <div className="flex gap-2">
                  <Input id="output-dir" className="min-w-0 flex-1" placeholder="例如 D:\CTF" value={outputDir} onChange={(event) => setOutputDir(event.target.value)} />
                  <Button type="button" variant="outline" disabled={pickingDirectory} onClick={() => void chooseDirectory()}>{pickingDirectory ? <Loader2 className="animate-spin" /> : <FolderOpen />} 选择文件夹</Button>
                </div>
                <p className="break-all text-xs text-muted-foreground">最终目录：{outputDir || "默认根目录"}/{category || "reverse"}/YYYY/MM/DD</p>
              </div>
              <div className="space-y-2">
                <Label htmlFor="category">分类目录</Label>
                <Input id="category" value={category} onChange={(event) => setCategory(event.target.value)} />
                <p className="text-xs text-muted-foreground">默认 reverse，重名日期目录使用 -1、-2</p>
              </div>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-4">
            <CardTitle className="flex items-center gap-2 text-lg"><Search className="h-5 w-5" /> 搜索题目</CardTitle>
            <CardDescription>名称支持模糊匹配，筛选条件与原站一致。</CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={submit} className="space-y-5">
              <div className="grid gap-4 md:grid-cols-2">
                <div className="space-y-2">
                  <Label htmlFor="name">题目名称</Label>
                  <Input id="name" placeholder="例如 keygen、crackme…" value={form.name} onChange={(event) => update("name", event.target.value)} />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="author">作者</Label>
                  <Input id="author" placeholder="作者用户名" value={form.author} onChange={(event) => update("author", event.target.value)} />
                </div>
              </div>
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
                <FilterSelect label="语言" value={form.language} onChange={(value) => update("language", value)} options={languages} />
                <FilterSelect label="架构" value={form.arch} onChange={(value) => update("arch", value)} options={architectures} />
                <FilterSelect label="平台" value={form.platform} onChange={(value) => update("platform", value)} options={platforms} />
                <div className="space-y-2">
                  <Label>难度范围</Label>
                  <div className="flex items-center gap-2">
                    <Select value={form.difficultyMin} onValueChange={(value) => update("difficultyMin", value)}><SelectTrigger><SelectValue /></SelectTrigger><SelectContent>{[1, 2, 3, 4, 5, 6].map((value) => <SelectItem key={value} value={String(value)}>{value}</SelectItem>)}</SelectContent></Select>
                    <span className="text-muted-foreground">–</span>
                    <Select value={form.difficultyMax} onValueChange={(value) => update("difficultyMax", value)}><SelectTrigger><SelectValue /></SelectTrigger><SelectContent>{[1, 2, 3, 4, 5, 6].map((value) => <SelectItem key={value} value={String(value)}>{value}</SelectItem>)}</SelectContent></Select>
                  </div>
                </div>
                <div className="space-y-2">
                  <Label>排序字段</Label>
                  <Select value={form.sort} onValueChange={(value) => update("sort", value)}><SelectTrigger><SelectValue /></SelectTrigger><SelectContent>{sortOptions.map(([value, label]) => <SelectItem key={value} value={value}>{label}</SelectItem>)}</SelectContent></Select>
                </div>
                <div className="space-y-2">
                  <Label>排序方向</Label>
                  <Select value={form.order} onValueChange={(value) => update("order", value)}><SelectTrigger><SelectValue /></SelectTrigger><SelectContent><SelectItem value="desc">降序</SelectItem><SelectItem value="asc">升序</SelectItem></SelectContent></Select>
                </div>
              </div>
              <div className="flex gap-3">
                <Button type="submit" disabled={loading}>{loading ? <Loader2 className="animate-spin" /> : <Search />} 搜索</Button>
                <Button type="button" variant="outline" onClick={reset}><RotateCcw /> 重置</Button>
              </div>
            </form>
          </CardContent>
        </Card>

        {error && <div role="alert" className="rounded-lg border border-destructive/30 bg-destructive/5 px-4 py-3 text-sm text-destructive">{error}</div>}

        {downloadResult && (
          <Card className="border-primary/40 bg-primary/5">
            <CardHeader className="pb-3">
              <CardTitle className="flex items-center gap-2 text-lg"><PackageCheck className="h-5 w-5" /> 下载与解压完成</CardTitle>
              <CardDescription>{downloadResult.crackme.name} · {downloadResult.crackme.id}</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 text-sm">
              <div><span className="font-medium">解压目录：</span><code className="break-all text-xs">{downloadResult.directory}</code></div>
              <div><span className="font-medium">ZIP：</span><code className="break-all text-xs">{downloadResult.archive}</code></div>
              {downloadResult.readme && <div><span className="font-medium">说明文件：</span><code className="break-all text-xs">{downloadResult.readme}</code></div>}
              <div className="flex flex-wrap gap-2">
                {downloadResult.files.map((file) => <Badge key={file} variant="secondary"><FileArchive className="mr-1 h-3 w-3" />{file}</Badge>)}
                {downloadResult.skipped.map((file) => <Badge key={file} variant="outline">已存在：{file}</Badge>)}
              </div>
            </CardContent>
          </Card>
        )}

        <Card>
          <CardHeader className="flex-row items-center justify-between space-y-0 pb-4">
            <div>
              <CardTitle className="text-lg">题目列表</CardTitle>
              <CardDescription className="mt-1.5">{loading ? "正在查询…" : `第 ${page} 页 · 本页 ${items.length} 个结果`}</CardDescription>
            </div>
            <div className="flex items-center gap-1">
              <Button variant="outline" size="icon" aria-label="上一页" disabled={loading || page <= 1} onClick={() => void runSearch(page - 1)}><ChevronLeft /></Button>
              <Button variant="outline" size="icon" aria-label="下一页" disabled={loading || items.length === 0} onClick={() => void runSearch(page + 1)}><ChevronRight /></Button>
            </div>
          </CardHeader>
          <CardContent className="p-0">
            <Table>
              <TableHeader>
                <TableRow><TableHead className="min-w-64 pl-6">名称</TableHead><TableHead>作者</TableHead><TableHead>难度 / 质量</TableHead><TableHead>语言 / 架构</TableHead><TableHead>平台</TableHead><TableHead>大小</TableHead><TableHead>上传日期</TableHead><TableHead className="pr-6 text-right">操作</TableHead></TableRow>
              </TableHeader>
              <TableBody>
                {loading && Array.from({ length: 8 }, (_, index) => <TableRow key={index}><TableCell colSpan={8} className="px-6"><Skeleton className="h-7 w-full" /></TableCell></TableRow>)}
                {!loading && items.map((item) => (
                  <TableRow key={item.id}>
                    <TableCell className="max-w-80 pl-6"><button className="text-left font-medium hover:text-primary hover:underline" onClick={() => void openDetail(item.id)}>{item.name}</button><div className="mt-1 font-mono text-[10px] text-muted-foreground">{item.id}</div></TableCell>
                    <TableCell>{item.author || "—"}</TableCell>
                    <TableCell><div className="flex gap-1"><Badge variant="outline">D {item.difficulty || "—"}</Badge><Badge variant="secondary">Q {item.quality || "—"}</Badge></div></TableCell>
                    <TableCell><div>{item.language || "—"}</div><div className="text-xs text-muted-foreground">{item.arch || "—"}</div></TableCell>
                    <TableCell>{item.platform || "—"}</TableCell>
                    <TableCell>{item.size || "—"}</TableCell>
                    <TableCell className="whitespace-nowrap text-muted-foreground">{item.date.split(" ")[0] || "—"}</TableCell>
                    <TableCell className="pr-6 text-right"><Button size="sm" variant="outline" disabled={downloadingId !== ""} onClick={() => void download(item.id)}>{downloadingId === item.id ? <Loader2 className="animate-spin" /> : <Download />} 下载</Button></TableCell>
                  </TableRow>
                ))}
                {!loading && items.length === 0 && <TableRow><TableCell colSpan={8} className="h-32 text-center text-muted-foreground">没有找到符合条件的题目，请调整筛选条件。</TableCell></TableRow>}
              </TableBody>
            </Table>
          </CardContent>
        </Card>

        <div className="flex items-start gap-3 rounded-lg border bg-card p-4 text-sm text-muted-foreground"><ShieldCheck className="mt-0.5 h-5 w-5 shrink-0 text-primary" /><p>工具只下载和解压，不会运行题目程序。来源不明的可执行文件请在虚拟机或沙箱中分析。每次下载都会新建日期目录；若目录已存在，会自动添加 -1、-2 后缀，不会覆盖已有题目。</p></div>
      </main>

      <footer className="border-t py-6 text-center text-xs text-muted-foreground"><div className="container flex items-center justify-center gap-2"><ArrowDownUp className="h-3 w-3" /> Flask API · React · TypeScript · shadcn/ui</div></footer>

      <Dialog open={detailOpen} onOpenChange={setDetailOpen}>
        <DialogContent>
          {detailLoading && <div className="flex h-40 items-center justify-center"><Loader2 className="h-6 w-6 animate-spin text-primary" /></div>}
          {selected && (
            <>
              <DialogHeader><DialogTitle>{selected.name}</DialogTitle><DialogDescription className="break-all font-mono text-xs">{selected.id}</DialogDescription></DialogHeader>
              <div className="grid grid-cols-2 gap-4 text-sm sm:grid-cols-3">
                <div><span className="text-muted-foreground">作者</span><div className="mt-1 font-medium">{selected.author || "—"}</div></div>
                <div><span className="text-muted-foreground">难度</span><div className="mt-1 font-medium">{selected.difficulty || "—"}</div></div>
                <div><span className="text-muted-foreground">质量</span><div className="mt-1 font-medium">{selected.quality || "—"}</div></div>
                <div><span className="text-muted-foreground">语言</span><div className="mt-1 font-medium">{selected.language || "—"}</div></div>
                <div><span className="text-muted-foreground">架构</span><div className="mt-1 font-medium">{selected.arch || "—"}</div></div>
                <div><span className="text-muted-foreground">平台</span><div className="mt-1 font-medium">{selected.platform || "—"}</div></div>
              </div>
              <Separator />
              <div><h3 className="mb-2 text-sm font-semibold">题目说明</h3><p className="whitespace-pre-wrap text-sm leading-6 text-muted-foreground">{selected.description || "暂无说明"}</p></div>
              {selected.labels.length > 0 && <div className="flex flex-wrap gap-2">{selected.labels.map((label) => <Badge key={label} variant="secondary">{label}</Badge>)}</div>}
              <div className="flex flex-wrap justify-end gap-3 pt-2">
                <Button variant="outline" asChild><a href={selected.url} target="_blank" rel="noreferrer">原站页面 <ExternalLink /></a></Button>
                <Button disabled={downloadingId !== ""} onClick={() => void download(selected.id)}>{downloadingId === selected.id ? <Loader2 className="animate-spin" /> : <Download />} 下载并解压</Button>
              </div>
            </>
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
}

export default App;
