/* Only translate interface messages and the built-in sample. User content stays intact. */
(() => {
  'use strict';
  const labels = {'zh-TW':'繁體中文','zh-CN':'简体中文',ja:'日本語',en:'English'};
  const memoryKey = 'open-agent-dashboard:language';
  const current = new URL(location.href);
  const boardPage = !!document.getElementById('layout-tools');
  const translated = boardPage || document.body.hasAttribute('data-translate');
  const skill = window.OPEN_AGENT_DASHBOARD_PREVIEW?.skill;
  if(skill?.words && !Object.hasOwn(labels,skill.lang)){
    // Keep the language tag even when the browser lacks its display name.
    try{labels[skill.lang]=new Intl.DisplayNames(skill.lang,{type:'language'}).of(skill.lang)}
    catch{labels[skill.lang]=skill.lang}
  }
  function language(){
    if(!translated)return 'zh-TW';
    if(skill){
      const selected=current.searchParams.get('lang');
      return Object.hasOwn(labels,selected)?selected:skill.lang;
    }
    let saved;
    try{saved=localStorage.getItem(memoryKey)}catch{saved=null}
    const lang=document.body.dataset.lang || current.searchParams.get('lang') || saved;
    return Object.hasOwn(labels,lang)?lang:preferred();
  }
  // Until someone chooses, follow the browser. Unlisted languages read English.
  function preferred(){
    for(const name of navigator.languages||[navigator.language]){
      if(/^zh\b/i.test(name))return /hant|tw|hk|mo/i.test(name)?'zh-TW':'zh-CN';
      if(/^ja\b/i.test(name))return 'ja';
      if(/^en\b/i.test(name))return 'en';
    }
    return 'en';
  }
  const lang=language();
  // Setup pages have no scripts, so the service reads the choice from this cookie.
  if(translated&&/^http/.test(location.protocol)){
    document.cookie='oad_lang='+lang+';path=/;max-age=31536000;samesite=strict';
  }
  const custom=skill?.words&&lang===skill.lang?skill.studio:null;
  const column=custom?2:Object.keys(labels).indexOf(lang)-1;
  const translatedLabel=text=>custom&&Object.hasOwn(custom,text)?custom[text]:text;
  // Keep this object valid JSON. The optional translate --studio command reads it directly.
  const messages={
    "全部": ["全部","すべて","All"],
    "自動搭配": ["自动搭配","自動選択","Automatic"],
    "搜尋點擊": ["搜索点击","検索クリック数","Search clicks"],
    "IG 瀏覽": ["IG 浏览","IG 閲覧数","IG views"],
    "X 瀏覽": ["X 浏览","X 閲覧数","X views"],
    "等候交件": ["等候交付","受信待ち","Pending"],
    "已交件": ["已交付","受信済み","Received"],
    "合計": ["合计","合計","Total"],
    "先核對曝光與點閱率的變化。": ["先核对曝光与点击率的变化。","まず表示回数とクリック率の変化を確認します。","Check impressions and click-through rate first."],
    "次": ["次","回","times"],
    "點圖放大": ["点图放大","クリックで拡大","Click to zoom"],
    "放大示範圖": ["放大演示图","サンプルを拡大","Enlarge sample"],
    "縮小示範圖": ["缩小演示图","縮小","Zoom out"],
    "捲動查看，點圖縮小": ["滚动查看，点图缩小","スクロールで移動、クリックで縮小","Scroll to explore. Click to zoom out."],
    "放大版面示意圖": ["放大布局示意图","レイアウトを拡大","Enlarge layout"],
    "上一張": ["上一张","前へ","Previous"],
    "下一張": ["下一张","次へ","Next"],
    "關閉預覽": ["关闭预览","プレビューを閉じる","Close preview"],
    "選用此版面": ["选用此布局","このレイアウトを使う","Use layout"],
    "回模板庫": ["回模板库","一覧に戻る","Back to gallery"],
    "保留版面": ["保留布局","選択を保存","Keep layout"],
    "下一套": ["下一套","次のデザイン","Next layout"],
    "試看中": ["预览中","プレビュー中","Preview"],
    "已選「": ["已选「","「","Selected “"],
    "」，可另外搭配分析區塊。": ["」，可另外搭配分析面板。","」を選びました。パネルを追加できます。","”. You can still change the panels."],
    "挑選看板版面": ["挑选看板布局","ダッシュボードを選ぶ","Choose a dashboard"],
    "下方是示範資料。略過這一步，系統會依需求搭配。": ["下方是演示数据。略过这一步，系统会依需求搭配。","表示はサンプルです。省略すると自動で選びます。","These are examples. Skip this step to let your agents choose."],
    "瀏覽 ": ["浏览 ","全","Browse "],
    " 套區塊組合": [" 套面板组合"," セットを見る"," panel sets"],
    "版面 · ": ["布局 · ","レイアウト · ","Layout · "],
    "分析區塊": ["分析面板","分析パネル","Panels"],
    "此瀏覽器": ["此浏览器","このブラウザ","This browser"],
    "看板預設": ["看板默认","標準設定","Board default"],
    "僅本次檢視": ["仅本次查看","今回のみ","This session"],
    "編輯組合": ["编辑组合","構成を編集","Edit panels"],
    "看板版面 · ": ["看板布局 · ","レイアウト · ","Layout · "],
    "編輯模板": ["编辑模板","テンプレートを編集","Edit layout"],
    "最多四套，請先移除一套。": ["最多四套，请先移除一套。","上限は4セットです。先に1つ外してください。","Remove a set first. You can combine up to four."],
    " 套": [" 套"," セット"," sets"],
    "預覽與排序 (": ["预览与排序 (","プレビューと並べ替え (","Preview & sort ("],
    "沒有符合的區塊組合，請更換關鍵字或分類。": ["没有符合的面板组合，请更换关键词或分类。","一致するセットがありません。検索語やカテゴリを変更してください。","No sets match. Try a different keyword or category."],
    " 套 · 示範資料": [" 套 · 演示数据"," セット · サンプル"," sets · Sample data"],
    "上移": ["上移","上へ","Move up"],
    "下移": ["下移","下へ","Move down"],
    "縮回": ["缩回","縮小","Narrow"],
    "全寬": ["全宽","全幅","Full width"],
    "恢復欄寬": ["恢复列宽","幅を戻す","Restore width"],
    "設為全寬": ["设为全宽","全幅にする","Make full width"],
    "隱藏": ["隐藏","隠す","Hide"],
    "加入": ["加入","追加","Add"],
    "已匯出版面設定，未包含看板資料或授權。": ["已导出布局设置，未包含看板数据或授权。","レイアウトを保存しました。データや認証情報は含みません。","Layout exported without data or credentials."],
    "已載入版面，確認後再套用。": ["已加载布局，确认后再应用。","読み込みました。内容を確認してから適用してください。","Layout loaded. Review it before applying."],
    "無法匯入，請選擇由模板庫匯出的 JSON。": ["无法导入，请选择由模板库导出的 JSON。","この画面から書き出した JSON を選んでください。","Choose a JSON file exported from this gallery."],
    "匯入版面": ["导入布局","読み込む","Import JSON"],
    "從 JSON 載入組合、順序與欄寬": ["从 JSON 加载组合、顺序与列宽","JSON からセット、順序、幅を読み込む","Load panel sets, order and widths from JSON"],
    "匯出版面": ["导出布局","書き出す","Export JSON"],
    "只匯出版面設定，不含資料與授權": ["只导出布局设置，不含数据与授权","データや認証情報を含めずレイアウトだけを書き出す","Export the layout without data or credentials"],
    "我的組合": ["我的组合","マイセット","My layout"],
    "選擇第一套模板，再加入其他模板，就能一起調整。": ["选择第一套模板，再加入其他模板，就能一起调整。","最初のセットを選ぶと他のセットと組み合わせて調整できます。","Pick a panel set to start combining and arranging panels."],
    "用目前資料試看": ["用当前数据预览","このデータで試す","Try with my data"],
    "放大示範畫面": ["放大演示画面","サンプルを拡大","Enlarge preview"],
    "改用建議搭配": ["改用建议搭配","おすすめを適用","Use suggested set"],
    "套用了「": ["已应用「","「","Applied “"],
    "」的建議區塊。": ["」的建议面板。","」のパネルを適用しました。","” panels."],
    "以「": ["以「","「","Replace current panels with “"],
    "」取代目前區塊": ["」取代目前面板","」でパネルを置き換える","”"],
    "分析組合": ["分析组合","分析セット","Panel sets"],
    "排序與欄寬 ↓": ["排序与列宽 ↓","順序と幅 ↓","Order & width ↓"],
    "目前看板": ["目前看板","現在のダッシュボード","Current dashboard"],
    "示範資料": ["演示数据","サンプルデータ","Sample data"],
    " · 已合併重複區塊": [" · 已合并重复面板"," · 重複は統合済み"," · Duplicates merged"],
    "區塊順序與欄寬": ["面板顺序与列宽","パネルの順序と幅","Panel order and width"],
    "已隱藏": ["已隐藏","非表示","Hidden"],
    "設計參考": ["设计参考","デザインの参考元","Design credits"],
    "版面編輯": ["布局编辑","レイアウト編集","Layout editor"],
    "模板庫": ["模板库","テンプレート","Templates"],
    "關閉模板庫": ["关闭模板库","一覧を閉じる","Close gallery"],
    "清空選擇": ["清空选择","クリア","Clear"],
    "搜尋模板、圖表或參考專案": ["搜索模板、图表或参考项目","テンプレート・グラフ・参考元を検索","Search layouts, charts or projects"],
    "搜尋模板": ["搜索模板","テンプレートを検索","Search templates"],
    "混搭分析區塊 ↓": ["混搭分析面板 ↓","パネルを選ぶ ↓","Mix panels ↓"],
    "整頁版面": ["整页布局","レイアウト","Layouts"],
    " 套 · 模擬資料": [" 套 · 模拟数据"," 件 · サンプル"," layouts · Sample data"],
    "整頁版面 ↑": ["整页布局 ↑","レイアウト ↑","Layouts ↑"],
    "還原看板預設": ["还原看板默认","標準に戻す","Restore default"],
    "恢復自動搭配": ["恢复自动搭配","自動選択に戻す","Use automatic layout"],
    "儲存共用版面": ["保存共用布局","共有レイアウトを保存","Save shared layout"],
    "選用組合": ["选用组合","この構成を使う","Use selection"],
    "套用到此瀏覽器": ["应用到此浏览器","ブラウザに保存","Apply in browser"],
    "只調整顯示，不影響資料或排程。": ["只调整显示，不影响数据或调度。","表示だけが変わります。データとスケジュールは変わりません。","Only the layout changes. Data and schedules stay the same."],
    "模板庫暫時無法載入，原有看板仍可使用。": ["模板库暂时无法加载，原有看板仍可使用。","一覧を読み込めません。既存のダッシュボードは引き続き使えます。","Gallery unavailable. You can still use your dashboard."],
    "日期,指標,數值,單位": ["日期,指标,数值,单位","日付,指標,値,単位","Date,Metric,Value,Unit"],
    "切換淺色": ["切换浅色","ライトモード","Light mode"],
    "切換深色": ["切换深色","ダークモード","Dark mode"],
    "關閉導覽": ["关闭导航","メニューを閉じる","Close menu"],
    "開啟導覽": ["开启导航","メニューを開く","Open menu"],
    "展開側欄": ["展开侧栏","サイドバーを開く","Expand sidebar"],
    "收合側欄": ["收起侧栏","サイドバーを閉じる","Collapse sidebar"],
    "切換導覽": ["切换导航","メニュー切替","Toggle menu"],
    "無法進入全螢幕": ["无法进入全屏","全画面にできません","Full screen unavailable"],
    "退出全螢幕": ["退出全屏","全画面を終了","Exit full screen"],
    "全螢幕": ["全屏","全画面","Full screen"],
    "工作區": ["工作区","ワークスペース","Workspace"],
    "看板總覽": ["看板总览","概要","Overview"],
    "指標明細": ["指标明细","指標の詳細","Metrics"],
    "Agent 協作": ["Agent 协作","エージェント","Agents"],
    "版面風格": ["布局风格","レイアウト","Layouts"],
    "每天": ["每天","毎日","Daily"],
    "每週": ["每周","毎週","Every "],
    "一二三四五六日": ["一二三四五六日","月火水木金土日","MTWTFSS"],
    "資料更新": ["数据更新","データ更新","Updates"],
    "指標": ["指标","指標","Metric"],
    "搜尋指標與版面": ["搜索指标与布局","指標とレイアウトを検索","Find a metric or layout"],
    "搜尋指標或版面": ["搜索指标或布局","指標やレイアウトを検索","Search metrics or layouts"],
    "關閉搜尋": ["关闭搜索","検索を閉じる","Close search"],
    "沒有符合的指標或版面。": ["没有符合的指标或布局。","該当する項目がありません。","No matches found."],
    "等待交件": ["等待交付","受信待ち","Pending"],
    "缺報": ["缺报","未受信","Missing"],
    "每日": ["每日","日別の","Daily · "],
    "最低": ["最低","最小","Low"],
    "最高": ["最高","最大","High"],
    "最新": ["最新","最新","Latest"],
    "最新值比區間最高值低 ": ["最新值比区间最高值低 ","最高値との差は ","Gap to peak · "],
    "僅比較有正值高峰的非負數據": ["仅比较有正值高峰的非负数据","負の値がなく、最大値が正の場合のみ比較","Requires nonnegative values and a positive peak"],
    "最新值占高峰比例": ["最新值占高峰比例","最高値に対する割合","Latest vs. peak"],
    "最新值為區間最高值": ["最新值为区间最高值","最新値が期間内の最高値です","Latest value is the peak"],
    "高峰日": ["高峰日","上位の日","Peak days"],
    "每日紀錄": ["每日记录","日別記録","Daily log"],
    " 天": [" 天","日間"," days"],
    "亮點為日均以上，空心為缺報": ["亮点为日均以上，空心为缺报","明るい点は平均以上、白抜きは未受信","Bright dots meet or exceed the mean. Hollow dots are missing."],
    "各指標最新值": ["各指标最新值","指標ごとの最新値","Latest by metric"],
    "週": ["周","",""],
    "單日數值": ["单日数值","日別の値","Daily value"],
    "單日數值 · ": ["单日数值 · ","日別の値 · ","Daily value · "],
    "低": ["低","低","Low"],
    "高": ["高","高","High"],
    "定位高峰日": ["定位高峰日","最高値の日へ","Jump to peak"],
    "區間最高 · ": ["区间最高 · ","期間内の最大値 · ","Peak · "],
    "每日分布": ["每日分布","日別分布","Daily activity"],
    "所有變化": ["所有变化","すべて","All changes"],
    "上升": ["上升","増加","Up"],
    "下降": ["下降","減少","Down"],
    "持平": ["持平","横ばい","Flat"],
    "待比較": ["待比较","比較待ち","Pending"],
    "查看 ": ["查看 ","詳細 ","View "],
    "無紀錄": ["无记录","記録なし","No data"],
    "搜尋指標": ["搜索指标","指標を検索","Find a metric"],
    "篩選變化": ["筛选变化","増減で絞り込む","Filter change"],
    "表格": ["表格","表","Table"],
    "分組看板": ["分组看板","ボード","Board"],
    "依變化排序": ["依变化排序","増減で並べ替え","Sort by change"],
    "指標名稱": ["指标名称","指標名","Metric"],
    "最新值": ["最新值","最新値","Latest"],
    "前期": ["前期","前期","Previous"],
    "本期": ["本期","今期","Current"],
    "截止日": ["截止日","集計日","As of"],
    "趨勢": ["趋势","推移","Trend"],
    " 筆": [" 笔","件"," records"],
    "變化率 ↑": ["变化率 ↑","増減率 ↑","Change ↑"],
    "變化率 ↓": ["变化率 ↓","増減率 ↓","Change ↓"],
    "沒有符合條件的指標。": ["没有符合条件的指标。","該当する指標はありません。","No metrics match."],
    "持平或上升": ["持平或上升","横ばい・増加","Flat or up"],
    "每期 ": ["每期 ","各 ","Periods of "],
    " 天，依各指標的截止日比較。": [" 天，依各指标的截止日比较。","日間、各指標の集計日を基準に比較。"," days, using each metric’s latest date."],
    "各指標以來源提供的最新日期為準。": ["各指标以来源提供的最新日期为准。","指標ごとに最新の報告日を使います。","Each metric uses its own latest reported date."],
    "比較指標": ["比较指标","比較する指標","Metric"],
    "變化方向": ["变化方向","増減の方向","Direction"],
    "最小差額": ["最小差额","最小差分","Min. difference"],
    "清除條件": ["清除条件","リセット","Reset"],
    "篩選器": ["筛选器","フィルター","Filters"],
    "套用篩選": ["应用筛选","適用","Apply filters"],
    "每日對照": ["每日对比","日別比較","Daily comparison"],
    "百分點": ["百分点","ポイント","pp"],
    "每日差額": ["每日差额","日別の差分","Daily differences"],
    " 相差 ": [" 相差 "," 差分 "," · Gap "],
    " 差距最大": [" 差距最大"," に最大の差"," · Largest gap"],
    "資料不足": ["数据不足","データ不足","Insufficient data"],
    " 相較 ": [" 相较 "," と "," vs. "],
    "，差額為 ": ["，差额为 "," の差は "," · Difference "],
    " 個百分點": [" 个百分点","ポイント"," pp"],
    "所選日期沒有可比較的數字。": ["所选日期没有可比较的数字。","選択した日付には比較できる値がありません。","No comparable values for this date."],
    "比較期間": ["比较期间","比較期間","Comparison period"],
    " 對照 ": [" 对比 "," と "," vs. "],
    "篩選只影響逐日分析，兩期": ["筛选只影响逐日分析，两期","日別分析のみを絞り込みます。両期間の","Filters only affect daily comparisons. The “"],
    "統計": ["统计","集計には"," totals"],
    "保留完整區間。": ["保留完整区间。","には全日分を含めます。","” statistic covers the entire period."],
    "變化分布": ["变化分布","増減の分布","Change distribution"],
    "篩選": ["筛选","絞り込み","Filter"],
    " · 兩期比較": [" · 两期比较"," · 期間比較"," · Period comparison"],
    "沒有符合條件的日期，請調整篩選。": ["没有符合条件的日期，请调整筛选。","該当する日がありません。条件を変更してください。","No days match. Adjust the filters."],
    "需要兩期的每日資料，收到後即可逐日對照。": ["需要两期的每日数据，收到后即可逐日对比。","両期間の日別データが揃うと比較できます。","Daily comparisons need data for both periods."],
    "已收到": ["已收到","受信済み","Received"],
    "等待資料": ["等待数据","データ待ち","Awaiting data"],
    "每日變化": ["每日变化","日別の増減","Daily changes"],
    "資料完整度": ["数据完整度","データ充足率","Coverage"],
    "等待來源交付資料": ["等待来源交付数据","データの受信待ち","Waiting for the source"],
    "切換完整清單": ["切换完整清单","一覧を開閉","Toggle full list"],
    "還原完整區間": ["还原完整区间","期間を戻す","Reset zoom"],
    "拖曳查看區間，按 Esc 還原": ["拖动查看区间，按 Esc 还原","ドラッグで拡大、Esc で戻る","Drag to zoom. Esc to reset."],
    "比較": ["比较","の比較"," comparison"],
    "最近一天": ["最近一天","直近の日","Latest day"],
    " 天比較 · ": [" 天比较 · ", "日間の比較 · ","-day comparison · "],
    "最近一天 · ": ["最近一天 · ","直近の日 · ","Latest day · "],
    "各項指標": ["各项指标","指標一覧","Metrics"],
    "漲跌幅": ["涨跌幅","増減率","Change"],
    " 天比較": [" 天比较","日間の比較","-day comparison"],
    "資料來源": ["数据来源","データソース","Sources"],
    "平台": ["平台","サービス","Platform"],
    "就緒狀態": ["就绪状态","状態","Readiness"],
    "已交付": ["已交付","受信済み","Received"],
    "查看狀態": ["查看状态","状態を確認","Check status"],
    "日期": ["日期","日付","Date"],
    "最高日": ["最高日","最高日","Highest day"],
    "最低日": ["最低日","最低日","Lowest day"],
    "每日數字": ["每日数字","日別の値","Daily values"],
    "起始": ["起始","初回","First"],
    "日值": ["日值","日別の値","Daily values"],
    "日值總數": ["日值总数","合計件数","Total records"],
    "請檢查連線": ["请检查连接","接続を確認してください","Check connection"],
    "尚未連結來源": ["尚未连接来源","未接続","No sources connected"],
    "這個指標目前沒有可讀的日值。": ["这个指标目前没有可读的日值。","この指標には日別の値がありません。","No daily values available yet."],
    " 的": [" 的"," の"," · "],
    "為 ": ["为 ","は "," · "],
    "在 ": ["在 ","の "," · "],
    " 筆有效資料中的平均值為 ": [" 笔有效数据中的平均值为 ","件の平均は "," records, mean "],
    "從 ": ["从 ","は "," moved from "],
    " 變為 ": [" 变为 "," から "," to "],
    " 天變化 ": [" 天变化 ","日間の変化は ","-day change "],
    "尚未累積完整的兩期數據。": ["尚未累积完整的两期数据。","まだ2期間分のデータが揃っていません。","Two complete periods are required."],
    "我能從本機看板查詢最高日、最低日、平均值、漲跌與交件狀態。可在問題中加上指標名稱。": ["我能从本地看板查询最高日、最低日、平均值、涨跌与交付状态。可在问题中加上指标名称。","最高日、最低日、平均値、増減、受信状況を確認できます。指標名も指定できます。","Ask for a peak, a low, the mean, a change or delivery status. Include the metric name if needed."],
    "這一期表現如何？": ["这一期表现如何？","今期の増減は？","What changed this period?"],
    "最高是哪天？": ["最高是哪天？","最高値はいつ？","Which day was highest?"],
    "查詢看板數字…": ["查询看板数字…","指標について質問…","Ask about this board…"],
    "輸入本機問題": ["输入本地问题","ダッシュボードに質問","Ask a local question"],
    "送出問題": ["送出问题","質問を送る","Send question"],
    "收合問答": ["收起问答","質問欄を閉じる","Collapse Q&A"],
    "平均值": ["平均值","平均値","Average"],
    "交件狀態": ["交付状态","受信状況","Delivery status"],
    "看板問答": ["看板问答","質問する","Ask this board"],
    "本機查詢": ["本地查询","ローカル検索","Local lookup"],
    "本機來源": ["本地来源","ローカル","Local source"],
    "切換趨勢指標": ["切换趋势指标","指標を切り替え","Change metric"],
    "資料流向": ["数据流向","データの流れ","Data flow"],
    "每筆日值依前一日的變化分類，缺報後重新起算。": ["每笔日值依前一日的变化分类，缺报后重新起算。","前日からの増減で分類。欠測の翌日は初回として扱います。","Grouped by daily change. A missing day resets the comparison."],
    "Agent 交件": ["Agent 交付","エージェントの報告","Agent deliveries"],
    "最新數值": ["最新数值","最新の値","Latest readings"],
    "較前 ": ["较前 ","直前の ","vs. previous "],
    " 天 · 期間比較": [" 天 · 期间比较","日間との比較"," days · Comparison"],
    "放大 ": ["放大 ","拡大 ","Enlarge "],
    "筆數": ["笔数","件数","Count"],
    "週期變化": ["周期变化","増減率","Change"],
    "指標統計": ["指标统计","指標別の統計","Metric statistics"],
    "下載 CSV": ["下载 CSV","CSV を保存","Download CSV"],
    "同步比對日期": ["同步比对日期","同じ日を比較","Compare the same date"],
    "逐日變化": ["逐日变化","日別の変化","Daily change"],
    "相對走勢 · 首筆非零值 = 100": ["相对走势 · 首笔非零值 = 100","相対推移 · 最初のゼロ以外の値 = 100","Relative trend · First nonzero value = 100"],
    "同步日期": ["同步日期","日付を同期","Sync date"],
    "指標明細與交件紀錄": ["指标明细与交付记录","指標の詳細と受信履歴","Metrics and delivery log"],
    " 項達到提醒門檻": [" 项达到提醒阈值","件が通知条件に該当"," alerts"],
    "顯示天數": ["显示天数","表示期間","Time range"],
    "最近 ": ["最近 ","直近 ","Last "],
    "查看交件狀態": ["查看交付状态","受信状況を確認","View delivery status"],
    " 個來源已交付": [" 个来源已交付"," 件のソースから受信"," sources delivered"],
    "總覽": ["总览","概要","Overview"],
    "來源狀態": ["来源状态","接続状況","Source status"],
    "工作區　›": ["工作区　?","ワークスペース ›","Workspace ›"],
    "切換看板問答": ["切换看板问答","質問欄の切替","Toggle Q&A"],
    "問答": ["问答","質問","Ask"],
    "展開或收合明細": ["展开或收起明细","詳細の開閉","Toggle details"],
    "達提醒門檻": ["达提醒阈值","通知条件に該当","Alert"],
    "資料不完整": ["数据不完整","データ不足","Incomplete"],
    "資料過期": ["数据过期","期限切れ","Outdated"],
    "無法判讀": ["无法判读","判定不可","Unavailable"],
    "剛開始記錄": ["刚开始记录","記録を始めました","Just getting started"],
    "每次更新會多一天的數字。從第二天起會畫出走勢。": ["每次更新会多一天的数字。从第二天起会画出走势。","更新のたびに 1 日分増えます。2 日目から推移を表示します。","Each update adds a day. The trend appears from the second day."],
    "記錄中": ["记录中","記録中","Recording"],
    "缺比較基準": ["缺比较基准","基準なし","No baseline"],
    "已比較": ["已比较","比較済み","Compared"],
    "已同步": ["已同步","同期済み","Synced"],
    "更新失敗": ["更新失败","更新失敗","Update failed"],
    "尚待授權": ["尚待授权","認証待ち","Access pending"],
    "Gmail 授權交辦": ["Gmail 授权交办","Gmail で依頼","Gmail delegation"],
    "Grok Bot 原生排程收件": ["Grok Bot 原生调度收件","Grok Bot の定期報告","Grok Bot routine"],
    "內建唯讀連線": ["内建只读连接","読み取り専用接続","Built-in read-only access"],
    "待綁定": ["待绑定","未接続","Not linked"],
    "離線模擬": ["离线模拟","オフラインデモ","Offline demo"],
    "沿用已驗證的資料": ["沿用已验证的数据","検証済みデータ","Verified data"],
    "本機 Agent": ["本地 Agent","ローカルエージェント","Local agent"],
    "本機 CSV": ["本地 CSV","ローカル CSV","Local CSV"],
    "由來源回報": ["由来源回报","ソースからの報告","Source report"],
    "GitHub 報表": ["GitHub 报表","GitHub レポート","GitHub report"],
    "無資料": ["无数据","データなし","No data"],
    "尚無紀錄": ["尚无记录","記録なし","No history"],
    "無前日資料": ["无前日数据","前日の値なし","No prior day"],
    "與前日持平": ["与前日持平","前日と同じ","Unchanged"],
    " 百分點": [" 百分点","ポイント"," pp"],
    "較前日": ["较前日","前日比","vs. yesterday"],
    "較前日增加": ["较前日增加","前日比増加 ","Up by "],
    "較前日減少": ["较前日减少","前日比減少 ","Down by "],
    "前一天 ": ["前一天 ","前日 ","Yesterday "],
    "待授權": ["待授权","認証待ち","Access needed"],
    "同步失敗": ["同步失败","同期失敗","Sync failed"],
    "已暫停": ["已暂停","一時停止中","Paused"],
    "全部資料與 Agent 均為離線模擬。": ["全部数据与 Agent 均为离线模拟。","データとエージェントはすべてサンプルです。","All data and agents are simulated offline."],
    "資料與 Agent 均為模擬": ["数据与 Agent 均为模拟","データとエージェントはサンプルです","Simulated data and agents"],
    "模擬排程": ["模拟调度","サンプルの日程","Demo schedule"],
    "快照預定時間": ["快照计划时间","記録予定","Snapshot time"],
    "下次更新": ["下次更新","次回更新","Next update"],
    "比較前後兩期，各 {} 天": ["比较前后两期，各 {} 天","各{}日間の比較","Two {}-day periods"],
    "跌幅門檻 {}%": ["跌幅阈值 {}%","下落率の通知基準 {}%","Alert at a {}% drop"],
    "{} 至 {}": ["{} 至 {}","{} ～ {}","{} – {}"],
    " 較 ": [" 较 "," と "," vs. "],
    " 少 ": [" 少 "," の減少幅 "," down "],
    " 多 ": [" 多 "," の増加幅 "," up "],
    "查看兩期單日差距最大的": ["查看两期单日差距最大的","最大の日別差を確認 · ","View the largest daily "],
    "下滑": ["下滑","下落","drop"],
    "{} 天": ["{} 天","{}日間","{} days"],
    "變化": ["变化","増減","Change"],
    "不比較": ["不比较","比較なし","No comparison"],
    "缺少 ": ["缺少 ","欠測 ","Missing "],
    " 等日期": [" 等日期"," ほか"," and more"],
    "最新值 ": ["最新值 ","最新値 ","Latest "],
    "本期 ": ["本期 ","今期 ","Current "],
    "相較前一期": ["相较前一期","前期比","vs. previous period"],
    "最近紀錄 · ": ["最近记录 · ","直近の記録 · ","Last entry · "],
    "資料日期": ["数据日期","日付","Date"],
    "缺少資料": ["缺少数据","データなし","Missing data"],
    "請在對話中索取授權連結。": ["请在对话中索取授权连接。","チャットで認証リンクを取得してください。","Ask your agent for an authorization link."],
    "收到每日數值後，這裡會顯示趨勢。": ["收到每日数值后，这里会显示趋势。","日別のデータを受け取ると推移を表示します。","The chart will appear after the first daily reading."],
    "等候首次交件": ["等候首次交付","初回の報告待ち","Waiting for first delivery"],
    "查看來源狀態": ["查看来源状态","接続状況を確認","Check source status"],
    "指標趨勢": ["指标趋势","指標の推移","Metric trend"],
    "請透過代理加入要追蹤的指標。": ["请透过代理加入要追踪的指标。","エージェントに追跡する指標を伝えてください。","Ask your agent to add a metric."],
    " 至 ": [" 至 "," ～ "," – "],
    "前期 ": ["前期 ","前期 ","Previous "],
    " 天，未補零": [" 天，未补零","日分未受信、空欄のまま表示"," days missing, left blank"],
    "共 ": ["共 ","合計 ","Total · "],
    " 筆日資料": [" 笔日数据","件の日別データ"," daily records"],
    "還沒有可繪製的數值": ["还没有可绘制的数值","グラフに表示できる値がありません","No values to plot yet"],
    "預定時間": ["计划时间","予定時刻","Scheduled"],
    "更新時間": ["更新时间","更新時刻","Updated"],
    "每天 {}": ["每天 {}","毎日 {}","Daily at {}"],
    "每 {} 天": ["每 {} 天","{}日ごと","Every {} days"],
    "每 {} 小時": ["每 {} 小时","{}時間ごと","Every {} hours"],
    "每 {} 分鐘": ["每 {} 分钟","{}分ごと","Every {} min"],
    "預期交付": ["预期交付","受信予定","Expected delivery"],
    "更新頻率": ["更新频率","更新頻度","Frequency"],
    "下次預期交件": ["下次预期交付","次回の受信予定","Next delivery"],
    "下次排程": ["下次调度","次回実行","Next run"],
    "連續自動更新": ["连续自动更新","連続更新","Consecutive updates"],
    "{} 期": ["{} 期","{}回","{} cycles"],
    "資料對象": ["数据对象","対象","Target"],
    "連接方式": ["连接方式","接続方法","Connection"],
    "應有資料日": ["应有数据日","データ予定日","Expected date"],
    "上次成功": ["上次成功","最終成功","Last success"],
    "各指標均有數值的日期 ": ["各指标均有数值的日期 ","全指標が揃った日数 ","Days with all metrics "],
    " 個指標": [" 个指标"," 指標"," metrics"],
    "協作分工": ["协作分工","担当と進捗","Agent tasks"],
    "已就緒 {} / {}": ["已就绪 {} / {}","準備完了 {} / {}","Ready {} / {}"],
    "{} / {} 正常": ["{} / {} 正常","{} / {} 正常","{} / {} healthy"],
    "尚未加入來源": ["尚未加入来源","ソース未登録","No sources yet"],
    "未確認": ["未确认","未確認","Unverified"],
    "（模擬）": ["（模拟）","（サンプル）"," (demo)"],
    "快照更新時間　": ["快照更新时间　","記録時刻　","Snapshot · "],
    "看板更新時間　": ["看板更新时间　","最終更新　","Updated · "],
    "目前沒有看板。告訴已連線的 Agent 你想追蹤的指標，建立後即可在這裡查看。": ["目前没有看板。告诉已连接的 Agent 你想追踪的指标，建立后即可在这里查看。","ダッシュボードはまだありません。接続したエージェントに追跡する指標を伝えてください。","No dashboards yet. Tell a connected agent what to track."],
    "離線預覽": ["离线预览","オフラインデモ","Offline demo"],
    "已連線": ["已连接","接続中","Connected"],
    "找不到看板": ["找不到看板","見つかりません","Not found"],
    "這個看板已不存在，請確認網址。": ["这个看板已不存在，请确认网址。","ダッシュボードがありません。URL を確認してください。","Dashboard missing. Check the address."],
    "檢視授權已失效。請回首頁重新開啟看板。": ["查看授权已失效。请回首页重新打开看板。","閲覧の有効期限が切れました。スタート画面からボードを開き直してください。","Your viewing access expired. Reopen the dashboard from the start page."],
    "連線中斷": ["连接中断","切断","Disconnected"],
    "無法重新讀取，以下保留上次成功的畫面。": ["无法重新读取，以下保留上次成功的画面。","更新できません。最後に取得した内容を表示します。","Refresh failed. Showing the last successful result."],
    "無法讀取看板，請確認網址及服務狀態。": ["无法读取看板，请确认网址及服务状态。","URL とサービスの稼働状況を確認してください。","Check the dashboard address and service status."],
    "更新畫面": ["更新画面","更新","Refresh"],
    "重新讀取已儲存的資料": ["重新读取已保存的数据","保存されたデータを再読み込み","Reload saved data"],
    "，使用左右方向鍵檢視每日數值。": ["，使用左右方向键查看每日数值。","。左右の矢印キーで日別の値を確認できます。",". Use left and right arrow keys to inspect dates."],
    "等候資料，收到後自動更新": ["等候数据，收到后自动更新","受信後に自動更新","Waiting for data. Updates automatically."],
    " · 最新日": [" · 最新日"," · 直近"," · Latest"],
    "湊齊兩期資料再排名": ["凑齐两期数据再排名","2期間分のデータで順位を表示","Ranking needs two periods"],
    "尚無完整比較期間": ["尚无完整比较期间","比較期間のデータが不足しています","No complete periods yet"],
    "各 ": ["各 ","各 ","Each "],
    "前期 / 本期 · 每列獨立刻度": ["前期 / 本期 · 每列独立刻度","前期 / 今期 · 行ごとに異なる尺度","Previous / current · Scaled per row"],
    "每日值": ["每日值","日別の値","Daily value"],
    "缺資料": ["缺数据","欠測","Missing"],
    "低 ": ["低 ","最小 ","Low "],
    "高 ": ["高 ","最大 ","High "],
    "來源就緒": ["来源就绪","準備済み","Sources ready"],
    "還有 ": ["还有 ","残り ","Pending · "],
    " 個待處理": [" 个待处理","件"," items"],
    "全部已就緒": ["全部已就绪","準備完了","All ready"],
    "已過期": ["已过期","期限切れ","Expired"],
    "尚無資料": ["尚无数据","データなし","No data yet"],
    "實際有值天數 / 已記錄期間天數": ["实际有值天数 / 已记录期间天数","受信日数 / 記録期間の日数","Days with data / Days recorded"],
    " · 有值日期的日均值": [" · 有值日期的日均值"," · 記録日の平均値"," · Mean on reported days"],
    " · 最近五天": [" · 最近五天"," · 直近5日間"," · Last five days"],
    "首日": ["首日","初日","First"],
    "相差 ": ["相差 ","差分 ","Gap "],
    "尚無法比較": ["尚无法比较","比較できません","No comparison yet"],
    "未設定跌幅門檻": ["未设置跌幅阈值","下落率の基準なし","No threshold set"],
    "週期跌幅達 ": ["周期跌幅达 ","期間内の下落率 ","Period drop of "],
    "已比較的指標均未達門檻": ["已比较的指标均未达阈值","通知条件に該当する指標はありません","No thresholds crossed"],
    "等待完整的比較資料": ["等待完整的比较数据","比較データ待ち","Waiting for complete periods"],
    "前期 → 本期 · 各列獨立比例": ["前期 → 本期 · 各列独立比例","前期 → 今期 · 行ごとに異なる尺度","Previous → current · Scaled per row"],
    "焦點趨勢": ["焦点趋势","主要な推移","Key trend"],
    "漲跌排行": ["涨跌排行","増減ランキング","Movers"],
    "前後期對照": ["前后期对比","前期との比較","Period comparison"],
    "多指標走勢": ["多指标走势","複数指標の推移","Multiple trends"],
    "每日柱狀圖": ["每日柱状图","日別棒グラフ","Daily bars"],
    "每日熱度": ["每日热度","ヒートマップ","Heatmap"],
    "交件進度": ["交付进度","受信状況","Delivery progress"],
    "Agent 分工": ["Agent 分工","担当分担","Agent roles"],
    "高低點": ["高低点","最高値と最低値","Highs and lows"],
    "星期分布": ["星期分布","曜日別分布","By weekday"],
    "逐日到件": ["逐日到件","日別受信状況","Daily delivery"],
    "每日明細": ["每日明细","日別の詳細","Daily records"],
    "近期變化": ["近期变化","直近の変化","Recent changes"],
    "比較摘要": ["比较摘要","比較サマリー","Comparison summary"],
    "提醒清單": ["提醒清单","通知一覧","Alerts"],
    "兩期變化線": ["两期变化线","前期と今期の推移","Period slopes"],
    "每日焦點": ["每日焦点","今日の注目点","Daily focus"],
    "營運": ["营运","運用","Operations"],
    "先看變化最大的指標與交件進度": ["先看变化最大的指标与交付进度","変動の大きい指標と受信状況を確認","Check the biggest movers and delivery progress"],
    "社群對照": ["社交平台对比","SNS 比較","Social trends"],
    "成長": ["成长","成長","Growth"],
    "逐一對照各平台的趨勢與週期表現": ["逐一对比各平台的趋势与周期表现","サービスごとの推移と期間別の実績を比較","Compare trends and periods across platforms"],
    "活躍日曆": ["活跃日历","活動カレンダー","Activity calendar"],
    "分布": ["分布","分布","Distribution"],
    "找出活躍日與高低峰": ["找出活跃日与高低峰","活動が多い日とピークを確認","Spot busy days, peaks and lows"],
    "異常追蹤": ["异常追踪","異常の追跡","Anomalies"],
    "監控": ["监控","監視","Monitoring"],
    "掌握門檻、異常走勢與缺報日期": ["掌握阈值、异常走势与缺报日期","通知条件、異常な推移、欠測日を確認","Find alerts, unusual trends and missing days"],
    "協作進度": ["协作进度","進捗状況","Team progress"],
    "協作": ["协作","連携","Team"],
    "檢查各來源的交件與授權": ["检查各来源的交付与授权","各ソースの報告と認証状況を確認","Check deliveries and access for each source"],
    "週報精選": ["周报精选","週間ハイライト","Weekly highlights"],
    "把週期結果濃縮成一頁": ["把周期结果浓缩成一页","期間の実績を1ページに集約","Summarize results on one page"],
    "主管晨報": ["主管晨报","朝の要点","Morning brief"],
    "先看本期成果，再看風險與負責人": ["先看本期成果，再看风险与负责人","今期の実績、リスクと担当者を確認","Review results, risks and owners"],
    "搜尋洞察": ["搜索洞察","検索の傾向","Search trends"],
    "追蹤搜尋量的變化與單日高點": ["追踪搜索量的变化与单日高点","検索流入の増減とピークを追跡","Check changes in search traffic and daily highs"],
    "星期節奏": ["星期节奏","曜日の傾向","Weekday patterns"],
    "比較星期幾的日均值較高": ["比较星期几的日均值较高","曜日ごとに平均値を比較","Compare daily averages by weekday"],
    "資料健檢": ["数据健检","データ点検","Data health"],
    "檢查指標缺口與來源狀態": ["检查指标缺口与来源状态","欠測や接続状況を確認","Check gaps and source status"],
    "交件清單": ["交付清单","報告一覧","Delivery list"],
    "對照 Agent 分工與資料是否到齊": ["对比 Agent 分工与数据是否到齐","担当ごとのデータ受信状況を確認","Match agent roles with received data"],
    "同期對照": ["同期对比","期間比較","Period review"],
    "對照每項指標的兩個完整期間": ["对比每项指标的两个完整期间","各指標を2期間で比較","Compare two full periods for each metric"],
    "工作總覽": ["工作总览","業務概要","Work overview"],
    "快速掃描多個來源的近況": ["快速扫描多个来源的近况","複数のソースの近況を一覧で確認","Scan recent activity across sources"],
    "網站流量": ["网站流量","サイト流入","Web traffic"],
    "辨識網站流量節奏與缺值": ["识别网站流量节奏与缺值","アクセスの傾向と欠測を確認","Find patterns and gaps in web traffic"],
    "波動區間": ["波动区间","変動幅","Daily range"],
    "把單日極值放回時間序列": ["把单日极值放回时间序列","時系列で各日のピークを特定","See peaks and lows in context"],
    "到件紀錄": ["到件记录","受信履歴","Delivery log"],
    "逐日追蹤資料回傳與來源責任": ["逐日追踪数据返回与来源责任","日別の受信状況と担当を確認","Check daily deliveries and ownership"],
    "團隊交接": ["团队交接","引き継ぎ","Team handoff"],
    "從異常來源找到聯絡對象": ["从异常来源找到联络对象","異常のあったソースから担当を確認","Find the owner of a source that needs attention"],
    "漲跌雷達": ["涨跌雷达","増減比較","Movers"],
    "依漲跌幅比較各個來源": ["依涨跌幅比较各个来源","増減率でソースを比較","Compare sources by percentage change"],
    "數字日誌": ["数字日志","数値ログ","Daily ledger"],
    "以每日原始數值核對趨勢": ["以每日原始数值核对趋势","元の数値から日別の傾向を確認","Check trends against raw daily values"],
    "開源專案": ["开源项目","開発プロジェクト","Open source"],
    "觀察星數或分叉數的每日快照": ["观察星数或派生数的每日快照","スターとフォークの件数を毎日記録","Track daily star and fork counts"],
    "時序細讀": ["时序细读","時系列の詳細","Time series"],
    "從每日柱形切到原始數字": ["从每日柱形切到原始数字","日別の棒グラフから実数を確認","Go from daily bars to raw values"],
    "缺報排查": ["缺报排查","欠測調査","Missing data"],
    "確認未達門檻或資料不足的原因": ["确认未达阈值或数据不足的原因","通知条件と未受信の理由を確認","Check thresholds and missing data"],
    "協作控制台": ["协作控制台","連携状況","Team console"],
    "在同一頁追蹤派工、交件及提醒": ["在同一页追踪派工、交付及提醒","作業、受信、通知をまとめて確認","Track tasks, deliveries and alerts together"],
    "變化拆解": ["变化拆解","変動分析","Change analysis"],
    "分辨單日波動與跨期變化": ["分辨单日波动与跨期变化","日ごとの変動と期間別の増減を確認","Separate daily swings from period changes"],
    "看成長與高峰，點選長條核對單日趨勢": ["看成长与高峰，点击柱形核对单日趋势","日別の成長とピークを確認","Explore growth and peaks by day"],
    "按 Ctrl + K 搜尋指標，或點選任一支長條查看當日數字。": ["按 Ctrl + K 搜索指标，或点击任一根柱子查看当日数字。","Ctrl + K で検索するか、棒グラフを選んでその日の値を確認します。","Press Ctrl + K to find a metric or select a bar to see that day."],
    "切換指標、拖曳放大區間，從排行定位日期": ["切换指标、拖动放大区间，从排行定位日期","期間を拡大し上位の日を特定","Zoom a trend and jump to ranked days"],
    "在主圖拖曳縮小日期範圍，點排行榜中的日期回到圖上查值。": ["在主图拖动缩小日期范围，点排行榜中的日期回到图上查值。","グラフをドラッグして拡大し、ランキングの日付を選ぶとその日の値が分かります。","Drag across the chart to zoom. Pick a ranked date to inspect it."],
    "同步比對曲線，切換圖例、排序百分位數": ["同步比对曲线，切换图例、排序百分位数","グラフを同期し分位数で並べ替え","Link charts and sort percentiles"],
    "沿時間軸移動同步查值，點圖例開關曲線，按欄名排序百分位數。": ["沿时间轴移动同步查值，点图例开关曲线，按列名排序百分位数。","時間軸上で値を比較し、凡例で線を切り替えます。列名で並べ替えられます。","Move along the timeline to compare charts. Select a legend or sort a column."],
    "用流向圖讀交件結果，從右側提問查值": ["用流向图读交付结果，从右侧提问查值","データの流れを追って質問","Follow deliveries and ask a question"],
    "點 Agent 查交件進度，或在問答欄輸入「Instagram 最高是哪天」。": ["点 Agent 查交付进度，或在问答栏输入「Instagram 最高是哪天」。","担当を選ぶか、質問欄に「Instagram の最高値はいつ？」と入力します。","Select an agent or ask “When was Instagram highest?”"],
    "整理每週報告，從點陣追查缺報與高峰": ["整理每周报告，从点阵追查缺报与高峰","点の並びで欠測とピークを確認","Trace missing days in a printable brief"],
    "點選日期圓點查值，或切換下方的指標圓圈，再列印週報。": ["点击日期圆点查值，或切换下方的指标圆圈，再打印周报。","日付の点で値を確認し、下の円で指標を切り替えて週報を印刷します。","Pick a dot for daily details or change metrics with the circles, then print."],
    "按日比較多個來源，對照高峰與缺報": ["按日比较多个来源，对比高峰与缺报","日別のピークと欠測を比較","Compare daily peaks and gaps"],
    "切換上方指標頁籤，選一天同步讀取曲線、長條和日曆。": ["切换上方指标选项卡，选一天同步读取曲线、柱形和日历。","指標のタブを切り替え、日付を選ぶと曲線・棒グラフ・カレンダーが連動します。","Switch metric tabs. Select a date to link the line, bars and heatmap."],
    "排序、搜尋指標，依漲跌分組查看": ["排序、搜索指标，依涨跌分组查看","指標を検索し増減別に分類","Find, sort and group by change"],
    "用關鍵字和方向縮小範圍，切到分組看板，點一筆查明細。": ["用关键词和方向缩小范围，切到分组看板，点一条查明细。","キーワードと増減で絞り込み、ボード表示で項目を選ぶと詳細が開きます。","Filter by keyword and direction. Switch to the board and select a record."],
    "篩選兩期差額，查出影響最大的日期": ["筛选两期差额，查出影响最大的日期","差が大きかった日を特定","Find the days behind a change"],
    "在篩選器選方向與最小差額，再點成對的長條核對兩期數字。": ["在筛选器选方向与最小差额，再点成对的柱形核对两期数字。","増減の方向と最小差分を選び、棒グラフで両期間の値を比較します。","Set a direction and minimum difference. Select a pair of bars to see both values."],
    "全螢幕看多個指標，切換變化與到件率": ["全屏看多个指标，切换变化与接收率","増減と充足率を全画面で比較","Compare changes or coverage full screen"],
    "切到資料完整度核對已收到的天數，點任一圓環追查趨勢。": ["切到数据完整度核对已收到的天数，点任一圆环追查趋势。","充足率で受信日数を確認し、円を選ぶと推移が表示されます。","Choose Coverage to check days received. Select a ring to see its trend."],
    "我的看板": ["我的看板","ダッシュボード","My boards"],
    "看板工具": ["看板工具","ツール","Dashboard tools"],
    "切換看板": ["切换看板","ボードの切替","Switch board"],
    "切換明暗": ["切换明暗","テーマを切り替え","Toggle theme"],
    "匯出 CSV": ["导出 CSV","CSV 出力","Export CSV"],
    "看板導覽": ["看板导航","メニュー","Dashboard menu"],
    "切換版面": ["切换布局","表示の切替","Switch layout"],
    "正在讀取看板…": ["正在读取看板…","読み込み中…","Loading dashboard…"],
    "模擬資料": ["模拟数据","サンプル","Sample data"],
    "趨勢圖顯示範圍": ["趋势图显示范围","表示範囲","Chart range"],
    "7 天": ["7 天","7日","7 days"],
    "14 天": ["14 天","14日","14 days"],
    "28 天": ["28 天","28日","28 days"],
    "列印週報": ["打印周报","週報を印刷","Print report"],
    "模板與版面": ["模板与布局","テンプレート","Templates"],
    "各指標最新日與前日變化，點選切換圖表": ["各指标最新日与前日变化，点击切换图表","最新値と前日比。指標を選択するとグラフが切り替わります。","Latest values and daily changes. Select a metric to switch charts."],
    "指標詳情": ["指标详情","指標の詳細","Metric details"],
    "圖表樣式": ["图表样式","グラフの種類","Chart type"],
    "折線圖": ["折线图","折れ線","Line"],
    "柱狀圖": ["柱状图","棒グラフ","Bars"],
    "對照前期": ["对比前期","前期と比較","Previous period"],
    "指標判讀": ["指标判读","指標の分析","Metric analysis"],
    "本期摘要": ["本期摘要","今期の概要","Period summary"],
    "本期比較與判斷依據": ["本期比较与判断依据","比較の根拠","Comparison details"],
    "此檢視頁需要 JavaScript。後端排程可獨立執行。": ["此查看页需要 JavaScript。后端调度可独立执行。","閲覧には JavaScript が必要です。定期処理は独立して動作します。","This view requires JavaScript. Scheduled tasks run separately."],
    "優先使用 Google 唯讀連線，或連結已能交付這些數字的 Agent。": ["优先使用 Google 只读连接，或连接已能交付这些数字的 Agent。","Google の読み取り専用接続か、該当データを持つエージェントを選んでください。","Connect Google with read-only access or choose an agent with the data."],
    "先查曝光和點閱率的變化，再比對各頁面的差異。": ["先查曝光和点击率的变化，再比对各页面的差异。","表示回数とクリック率を調べ、ページごとの違いを確認してください。","Check impressions and click-through rates, then compare individual pages."],
    "授權本人 Gmail 後，由 OpenAgent Dashboard 定時向助理交辦並核對回信，首筆資料待驗證。": ["授权本人 Gmail 后，由 OpenAgent Dashboard 定时向助手分配任务并核对回信，首笔数据待验证。","Gmail の認証後に依頼と返信確認を定期実行します。初回のデータ確認が必要です。","Once Gmail is authorized, the service sends requests and checks replies. The first delivery needs verification."],
    "搜尋與社群週報": ["搜索与社交媒体周报","検索と SNS の週報","Search and social"],
    "會準備試跑及建立排程的指令，請在 Grok Bot 確認送出。": ["会准备试跑及建立调度的指令，请在 Grok Bot 确认送出。","試行と定期実行の依頼を Grok Bot で確認して送信してください。","Confirm the trial and routine in Grok Bot."],
    "未開啟通知": ["未开启通知","通知オフ","Notifications off"],
    "每天八點比較搜尋點擊、Instagram 與 X 的瀏覽，週比跌兩成才提醒。": ["每天八点比较搜索点击、Instagram 与 X 的浏览，周比跌两成才提醒。","毎朝8時に検索クリック数、Instagram と X の閲覧数を比較し、前週比で20%以上減少したら通知。","Compare search clicks, Instagram and X views at 8 AM. Alert on a weekly drop of 20% or more."],
    "瀏覽": ["浏览","閲覧数","views"],
    "示範交件，未連線至真實帳號。": ["演示交付，未连接至真实账号。","サンプルの報告です。実際のアカウントには接続していません。","Sample delivery. No real accounts connected."],
    "離線示範": ["离线演示","オフラインデモ","Offline demo"],
    "項達到提醒門檻": ["项达到提醒阈值","件が通知条件に該当","metrics reached the alert threshold"],
    "。": ["。","。","."],
    "，": ["，","、",", "],
    "（截至 ": ["（截至 ","（集計日 "," (as of "],
    "Instagram 瀏覽": ["Instagram 浏览","Instagram 閲覧数","Instagram views"],
    "來源": ["来源","取得元","Source"],
    "回首頁": ["回首页","スタート画面へ","Back to start page"],
    "新增看板": ["新建看板","新しいボード","New dashboard"],
    "想追蹤什麼？": ["想追踪什么？","何を追跡しますか？","What do you want to track?"],
    "本機版": ["本地版","ローカル版","Local"],
    "寫下想看的數字和時間，看板會馬上建立，再一步一步帶你連結資料。": ["写下想看的数字和时间，看板会马上创建，再一步一步带你连接数据。","見たい数字と時間を書くと、すぐにボードができます。データの接続は一歩ずつ案内します。","Write the numbers and timing you want. Your dashboard is created right away, then you connect the data one step at a time."],
    "免登入，馬上有數字": ["免登录，马上有数字","ログイン不要、すぐ表示","No sign-in, instant numbers"],
    "需要 Google 帳號或報表檔": ["需要 Google 账号或报表文件","Google アカウントか CSV が必要","Needs Google or a report file"],
    "需要 AI 助理帳號或報表檔": ["需要 AI 助手账号或报表文件","AI アシスタントか CSV が必要","Needs an AI assistant or a report file"],
    "繼續設定": ["继续设置","設定を続ける","Continue setup"],
    "已連結": ["已连接","接続済み","Connected"],
    "設定進度": ["设置进度","設定の進み具合","Setup progress"],
    "連結資料": ["连接数据","データを接続","Connect data"],
    "已連結 {} / {} 個資料來源": ["已连接 {} / {} 个数据来源","データソース {} / {} 件を接続済み","{} of {} data sources connected"],
    "{} 個來源沒有更新成功": ["{} 个来源没有更新成功","{} 件のデータソースを更新できませんでした","{} sources could not update"],
    " 顯示的是上次收到的數字。": [" 显示的是上次收到的数字。"," は前回受け取った数字を表示しています。"," shows the last numbers received."],
    "稍後會自動再試。": ["稍后会自动重试。","しばらくすると自動で再試行します。","It will try again on its own."],
    "來源沒有更新成功": ["来源没有更新成功","データソースを更新できませんでした","This source could not update"],
    "正在讀取": ["正在读取","読み込み中","Loading"],
    "第一次讀取通常需要幾秒。": ["第一次读取通常需要几秒。","初回の読み込みには数秒かかります。","The first reading usually takes a few seconds."],
    "檢查連線": ["检查连接","接続を確認","Check connection"],
    " 還沒有數字。": [" 还没有数字。"," の数字はまだありません。",": no numbers yet."],
    "連結資料來源後，數字會顯示在這裡。": ["连接数据来源后，数字会显示在这里。","データソースを接続すると、ここに数字が表示されます。","Numbers appear here once the source is connected."],
    "請從這台電腦開啟首頁，在「我的看板」選擇繼續設定。": ["请从这台电脑打开首页，在「我的看板」选择继续设置。","この PC でスタート画面を開き、「ダッシュボード」から設定を続けてください。","On this computer, open the start page and choose Continue setup under My boards."],
    "免登入：維基百科、npm、PyPI、公開 GitHub。需要連結：Google 搜尋、GA4、Instagram、Facebook、Threads、X。請勿填入密碼或金鑰。": ["免登录：维基百科、npm、PyPI、公开 GitHub。需要连接：Google 搜索、GA4、Instagram、Facebook、Threads、X。请勿填写密码或密钥。","ログイン不要：Wikipedia、npm、PyPI、公開 GitHub。接続が必要：Google 検索、GA4、Instagram、Facebook、Threads、X。パスワードやキーは入力しないでください。","No sign-in: Wikipedia, npm, PyPI, public GitHub. Needs a connection: Google Search, GA4, Instagram, Facebook, Threads, X. Never enter passwords or keys."],
    "話題熱度": ["话题热度","話題の動き","Topic interest"],
    "開源專案": ["开源项目","オープンソース","Open source"],
    "免登入，馬上看到 60 天走勢": ["免登录，马上看到 60 天走势","ログイン不要、60 日分をすぐ表示","No sign-in, 60 days right away"],
    "每天早上八點看維基百科「人工智慧」和「機器學習」的瀏覽量": ["每天早上八点看维基百科「人工智能」和「机器学习」的浏览量","毎朝8時にウィキペディアの「人工知能」と「機械学習」の閲覧数を見る","Every day at 08:00, show Wikipedia views for \"Artificial intelligence\" and \"Machine learning\""],
    "每天早上八點看 npm react 和 vue 的下載量，還有 GitHub facebook/react 的星數": ["每天早上八点看 npm react 和 vue 的下载量，还有 GitHub facebook/react 的星数","毎朝8時に npm react と vue のダウンロード数、GitHub facebook/react のスター数を見る","Every day at 08:00, show npm react and vue downloads and GitHub facebook/react stars"],
    "條目瀏覽": ["条目浏览","記事の閲覧数","Page views"],
    "下載": ["下载","ダウンロード","Downloads"],
    "維基百科": ["维基百科","ウィキペディア","Wikipedia"],
    "填入範例": ["填入示例","入力例","Examples"],
    "搜尋週報": ["搜索周报","検索の週報","Search report"],
    "社群追蹤": ["社交追踪","SNS","Social"],
    "追蹤需求": ["追踪需求","追跡したい内容","What to track"],
    "建立看板": ["创建看板","ボードを作成","Create dashboard"],
    "品牌營運總覽": ["品牌运营总览","ブランドの概況","Brand overview"],
    "追蹤自然搜尋與網站流量，觀察內容調整後的成效。": ["追踪自然搜索与网站流量，观察内容调整后的成效。","自然検索とサイトのアクセスを追跡し、コンテンツ変更後の効果を確認します。","Track organic search and website traffic to see how content changes perform."],
    "先看示範": ["先看演示","サンプルを見る","View sample"],
    "查看看板": ["查看看板","ボードを開く","Open dashboard"],
    "看板設定": ["看板设置","ボードの設定","Dashboard settings"],
    "（示範）": ["（演示）","（サンプル）"," (sample)"],
    "關閉此頁後，看板仍會在這台電腦上更新。電腦休眠或服務停止時，更新會暫停。": ["关闭此页后，看板仍会在这台电脑上更新。电脑休眠或服务停止时，更新会暂停。","このページを閉じても、この PC で更新は続きます。スリープ中やサービス停止中は更新も止まります。","Dashboards keep updating on this computer after you close this page. Updates pause while it sleeps or the service is stopped."],
    "從這台電腦開啟首頁": ["从这台电脑打开首页","この PC からスタート画面を開く","Open the start page from this computer"],
    "首頁可以建立和管理看板，需要從這台電腦的啟動程式開啟。": ["首页可以创建和管理看板，需要从这台电脑的启动程序打开。","スタート画面ではボードの作成と管理ができるため、この PC の起動ファイルから開く必要があります。","The start page can create and manage dashboards, so it opens from the launcher on this computer."],
    "Windows 請再雙擊一次 OpenAgentDashboard.cmd。": ["Windows 请再双击一次 OpenAgentDashboard.cmd。","Windows では OpenAgentDashboard.cmd をもう一度ダブルクリックしてください。","On Windows, double-click OpenAgentDashboard.cmd again."],
    "其他系統請在專案資料夾執行 uv run --frozen open_agent_dashboard.py welcome，或請 Agent 重新取得連結。": ["其他系统请在项目文件夹执行 uv run --frozen open_agent_dashboard.py welcome，或请 Agent 重新获取链接。","他の OS ではプロジェクトのフォルダで uv run --frozen open_agent_dashboard.py welcome を実行するか、エージェントに新しいリンクを依頼してください。","On other systems, run uv run --frozen open_agent_dashboard.py welcome in the project folder, or ask your agent for a new link."],
    "每天早上八點追蹤搜尋點擊和 Instagram 瀏覽量，比上週少兩成就提醒我。": ["每天早上八点追踪搜索点击和 Instagram 浏览量，比上周少两成就提醒我。","毎朝8時に検索クリック数と Instagram の閲覧数を追跡し、先週より 20% 下がったら知らせて。","Every day at 08:00, track search clicks and Instagram views. Alert me if any drop by 20% week over week."],
    "每天早上八點追蹤搜尋點擊，週比下降 20% 通知我，用數據週報版面": ["每天早上八点追踪搜索点击，周比下降 20% 通知我，用数据周报样式","毎朝8時に検索クリックを追跡し、前週比 20% 下がったら通知、Weekly Brief スタイル","Every day at 08:00, track search clicks. Alert me if they drop by 20% week over week, use Weekly Brief style"],
    "每天早上八點看 Instagram、Threads 和 X 的瀏覽量，用 Grafana 風格，搭配社群對照和活躍日曆": ["每天早上八点看 Instagram、Threads 和 X 的浏览量，用 Grafana 风格","毎朝8時に Instagram、Threads、X の閲覧数を見る、Grafana スタイル","Every day at 08:00, track Instagram views, Threads views and X views, use Grafana style"]
  };
  function tx(key,...args){
    const phrase=Array.isArray(key)?key.join('{}'):key;
    const text=translatedLabel(messages[phrase]?.[column]??phrase);
    let i=0;
    return args.length?text.replaceAll('{}',()=>args[i++]):text;
  }
  function plural(count,phrase){
    const unit=tx(phrase);
    return count+(lang==='en'&&count===1?unit.replace(/s$/,''):unit);
  }
  function suffix(unit){
    if(!unit)return '';
    return (column===2?' ':'')+unit;
  }
  function translateIndex(){
    document.documentElement.lang=lang;
    if(column<0)return;
    if(!boardPage)document.title=document.title.split(' · ').map(part=>tx(part)).join(' · ');
    for(const el of document.querySelectorAll('body :not(script):not(noscript):not([data-user])')){
      for(const attr of ['aria-label','title','placeholder','data-goal']){
        if(el.hasAttribute(attr))el.setAttribute(attr,tx(el.getAttribute(attr)));
      }
      for(const child of el.childNodes){
        if(child.nodeType===Node.TEXT_NODE&&Object.hasOwn(messages,child.data))child.data=tx(child.data);
      }
    }
  }
  function catalog(source){
    if(column<0)return source;
    const data=structuredClone(source);
    for(const [key,name] of Object.entries(data.blocks))data.blocks[key]=tx(name);
    for(const set of Object.values(data.presets)){
      for(const key of ['name','description','category'])set[key]=tx(set[key]);
    }
    for(const v of Object.values(data.views)){
      v.name=translatedLabel([v.cn,v.ja,v.title][column]);
      v.hint=tx(v.hint);
      v.description=tx(v.description);
    }
    return data;
  }
  function sample(source){
    if(column>=0&&source.demo&&source.title==='品牌營運總覽')return {...source,title:tx(source.title),goal:tx(source.goal)};
    if(column<0||!source.demo||!source.automation||!source.insights?.checks||source.title!=='搜尋與社群週報')return source;
    const data=structuredClone(source);
    data.title=tx(data.title);
    data.goal=tx(data.goal);
    for(const row of [...data.metrics,...data.insights.checks]){
      for(const key of ['label','unit','aggregation','action']){
        if(row[key])row[key]=tx(row[key]);
      }
    }
    const a=data.automation;
    a.delivery=tx(a.delivery);
    a.state=tx(a.state);
    a.warnings=(a.warnings||[]).map(m=>tx(m));
    for(const role of a.roles||[]){
      role.status=tx(role.status);
      role.reason=tx(role.reason);
      role.agent=role.agent?.replace('（模擬）',tx('（模擬）'));
    }
    const info=data.insights;
    info.headline=info.headline?.replace(/(\d+) 項達到提醒門檻/,(_,n)=>plural(Number(n),' 項達到提醒門檻'));
    if(!info.summary)return data;
    for(const phrase of ['搜尋點擊','（截至 ','合計','次','先查曝光和點閱率的變化，再比對各頁面的差異。']){
      info.summary=info.summary.replace(phrase,tx(phrase));
    }
    if(lang==='en')info.summary=info.summary.replaceAll('）',') ').replaceAll('（',' (').replaceAll('。','. ').replaceAll(') .',').');
    return data;
  }
  function reload(choice,hash){
    if(skill){
      // A file remembers a switch in its own URL, independently of other dashboards.
      const url=new URL(location.href);
      url.searchParams.set('lang',choice);
      url.hash=hash;
      location.replace(url.href);
      return;
    }
    let remembered=true;
    try{localStorage.setItem(memoryKey,choice)}catch{remembered=false}
    const url=new URL(location.href);
    // An old ?lang= would override the choice on the next visit to this page.
    if(remembered)url.searchParams.delete('lang');
    else url.searchParams.set('lang',choice);
    url.hash=hash;
    if(url.href===location.href)return location.reload();
    try{
      history.replaceState(null,'',url.href);
      location.reload();
    }catch{location.replace(url.href)}
  }
  function chooser({id,hash='',onChange}){
    const select=document.createElement('select');
    select.id=id;
    select.setAttribute('aria-label','Language / 語言 / 语言 / 言語');
    for(const [id,label] of Object.entries(labels))select.add(new Option(label,id,false,id===lang));
    select.onchange=()=>{
      onChange?.();
      reload(select.value,hash);
    };
    return select;
  }
  function mountChooser(){
    const host=document.getElementById('language');
    if(!host)return;
    const globe=document.createElementNS('http://www.w3.org/2000/svg','svg');
    for(const [key,value] of Object.entries({viewBox:'0 0 24 24',width:17,height:17,'aria-hidden':'true'}))globe.setAttribute(key,value);
    const path=document.createElementNS(globe.namespaceURI,'path');
    path.setAttribute('d','M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0ZM3 12h18M12 3c5 5 5 13 0 18-5-5-5-13 0-18Z');
    globe.append(path);
    const select=chooser({id:'page-lang',onChange:()=>window.dispatchEvent(new Event('languagechosen'))});
    select.title=select.getAttribute('aria-label');
    host.className='lang-menu';
    host.append(globe,select);
  }
  if(translated){
    translateIndex();
    mountChooser();
  }
  const weekday=new Intl.DateTimeFormat(lang,{weekday:column===2?'short':'narrow',timeZone:'UTC'});
  const weekdays=Array.from({length:7},(_,i)=>weekday.format(Date.UTC(2024,0,i+1)));
  const dates=new Intl.DateTimeFormat(lang,{month:'2-digit',day:'2-digit',timeZone:'UTC'});
  const short=day=>day?dates.format(new Date(day)):'—';
  const decimal=new Intl.NumberFormat(lang,{maximumFractionDigits:2});
  const small=new Intl.NumberFormat(lang,{maximumSignificantDigits:4});
  const number=v=>Number.isFinite(v)?(Math.abs(v)<1&&v?small:decimal).format(v):'—';
  const value=(v,m)=>number(v)+(!Number.isFinite(v)?'':m?.format==='percent'?'%':m?.currency?' '+m.currency:'');
  const compact=digits=>new Intl.NumberFormat(lang,{notation:'compact',maximumFractionDigits:digits});
  window.BoardLocale={tx,lang,catalog,sample,chooser,weekdays,plural,suffix,number,value,compact,short};
})();
