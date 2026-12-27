package io.meshctx.phone;

import android.Manifest;
import android.app.*;
import android.content.*;
import android.content.pm.PackageManager;
import android.graphics.*;
import android.graphics.drawable.GradientDrawable;
import android.os.*;
import android.text.*;
import android.view.*;
import android.widget.*;
import org.json.*;
import java.util.*;
import java.util.concurrent.*;

public final class MainActivity extends Activity {
    static final int BG=0xff0a1821,CARD=0xff132f3d,FG=0xfff2fafb,DIM=0xffacc5ce,SEA=0xff70e6cb,
        LINE=0xff30505f,ACCENT=0xff14544f, RED=0xffffafb2;
    final Handler ui=new Handler(Looper.getMainLooper());
    final ExecutorService io=Executors.newSingleThreadExecutor();
    final Runnable tick=this::synchronize;
    Link link;
    JSONObject session;
    TextView status;
    ScrollView scroll;
    LinearLayout root, feed;
    EditText draft, name, code;
    Button pair;
    boolean visible, busy, online;
    int epoch;
    long clockOffset;
    String shared="";
    static final String[][] LANGS={{"zh","中文"},{"en","English"},{"ja","日本語"},{"ko","한국어"},
        {"de","Deutsch"},{"fr","Français"},{"it","Italiano"},{"es","Español"},{"ru","Русский"},
        {"ar","العربية"},{"he","עברית"},{"fa","فارسی"}};

    String t(String key){return link.words.optString(key,key);}
    int dp(int v){return Math.round(v*getResources().getDisplayMetrics().density);}
    GradientDrawable shape(int fill,int edge,int radius){
        GradientDrawable s=new GradientDrawable();
        s.setColor(fill);s.setCornerRadius(dp(radius));s.setStroke(dp(1),edge);return s;
    }
    LinearLayout box(boolean horizontal) {
        LinearLayout v=new LinearLayout(this);
        v.setOrientation(horizontal?LinearLayout.HORIZONTAL:LinearLayout.VERTICAL);
        if(horizontal)v.setGravity(Gravity.CENTER_VERTICAL);
        return v;
    }
    <T extends View>T add(LinearLayout parent,T v,int width,int height,float weight,int top){
        LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(width,height,weight);
        p.topMargin=dp(top);parent.addView(v,p);return v;
    }
    <T extends View>T line(LinearLayout parent,T v,int margin){return add(parent,v,-1,-2,0,margin);}
    TextView label(String value,int size,int color,boolean bold){
        TextView v=new TextView(this);v.setText(value);v.setTextColor(color);v.setTextSize(size);
        if(bold)v.setTypeface(Typeface.DEFAULT_BOLD);
        return v;
    }
    Button button(String text,boolean primary,Runnable run) {
        Button b=new Button(this);
        b.setText(text);b.setAllCaps(false);b.setTextSize(15);b.setMinHeight(dp(44));b.setMinWidth(dp(52));
        b.setTextColor(primary?BG:FG);b.setTypeface(Typeface.DEFAULT_BOLD);
        b.setPadding(dp(13),dp(7),dp(13),dp(7));
        b.setBackground(shape(primary?SEA:CARD,primary?SEA:LINE,12));
        b.setOnClickListener(v->run.run());
        return b;
    }
    EditText field(String hint,int max){
        EditText v=new EditText(this);
        v.setBackground(shape(BG,LINE,12));v.setTextColor(FG);v.setHint(hint);v.setTextSize(16);
        v.setHintTextColor(DIM);v.setMinHeight(dp(47));v.setPadding(dp(13),dp(10),dp(13),dp(10));
        v.setFilters(new InputFilter[]{new InputFilter.LengthFilter(max)});
        v.setMaxLines(4);v.setSaveEnabled(false);return v;
    }
    void notifyText(String key){Toast.makeText(this,t(key),Toast.LENGTH_SHORT).show();}
    @Override public void onCreate(Bundle state){
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        try{
            link=new Link(this);
            session=link.restore();
        } catch(Exception e){
            if(link==null){finish();return;}
            notifyText("lost");
        }
        readShare(getIntent());
        build();
    }
    @Override protected void onNewIntent(Intent intent){
        super.onNewIntent(intent);
        readShare(intent);
        if(draft!=null && !shared.isEmpty()){
            String incoming=shared;
            shared="";
            if(draft.length()==0)draft.setText(incoming);
            else {
                EditText target=draft;
                new AlertDialog.Builder(this).setTitle(t("message")).setMessage(incoming)
                    .setPositiveButton(t("ok"),(d,i)->{if(target==draft)target.setText(incoming);})
                    .setNegativeButton(t("cancel"),null).show();
            }
        }
    }
    void readShare(Intent intent){
        if(Intent.ACTION_SEND.equals(intent.getAction()) && "text/plain".equals(intent.getType())){
            String text=intent.getStringExtra(Intent.EXTRA_TEXT);
            if(text!=null)shared=text.substring(0,Math.min(text.length(),2000));
        }
    }
    void language(){
        String[] names=new String[LANGS.length];
        for(int i=0;i<names.length;i++)names[i]=LANGS[i][1];
        new AlertDialog.Builder(this).setItems(names,(d,i)->{
            link.prefs.edit().putString("locale",LANGS[i][0]).apply();
            if(draft!=null)shared=draft.getText().toString();
            try{link=new Link(this);build();}catch(Exception ex){notifyText("error");}
        }).show();
    }
    void build(){
        root=box(false);root.setBackgroundColor(BG);
        String locale=link.prefs.getString("locale",Locale.getDefault().getLanguage());
        root.setLayoutDirection(Arrays.asList("fa","ar","he","iw").contains(locale)?View.LAYOUT_DIRECTION_RTL:View.LAYOUT_DIRECTION_LTR);
        root.setPadding(dp(16),dp(13),dp(16),dp(14));
        if(Build.VERSION.SDK_INT>=35)root.setOnApplyWindowInsetsListener((view,insets)->{
            view.setPadding(dp(16),dp(13)+insets.getSystemWindowInsetTop(),dp(16),
                    dp(14)+insets.getSystemWindowInsetBottom());
            return insets;
        });
        LinearLayout header=line(root,box(true),0);
        add(header,label("◈ MeshCtx",22,SEA,true),0,-2,1,0);
        header.addView(button("文 / A",false,this::language));
        setContentView(root);
        draft=null;
        if(session==null)pairPage();else chatPage();
    }
    void pairPage(){
        ScrollView view=add(root,new ScrollView(this),-1,0,1,0);
        LinearLayout form=box(false);view.addView(form);
        line(form,label(t("title"),28,FG,true),27);
        line(form,label(t("pairHelp"),16,DIM,false),8);
        line(form,label(t("name"),14,DIM,true),22);
        name=line(form,field(t("name"),48),6);name.setSingleLine(true);name.setText(Build.MODEL);
        line(form,button(t("scan"),true,this::scan),20);
        line(form,button(t("image"),false,()->{
            try{startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
                    .setType("image/*"),43);}catch(Exception e){notifyText("unavailable");}
        }),10);
        code=line(form,field(t("code"),1024),14);
        code.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_PASSWORD);
        pair=line(form,button(t("pair"),false,()->checkPair(code.getText().toString())),10);
        status=line(form,label(t("secret"),14,DIM,false),15);
        line(form,button(t("apps"),false,()->appPicker("")),25);
    }
    void scan(){
        if(checkSelfPermission(Manifest.permission.CAMERA)!=PackageManager.PERMISSION_GRANTED)
            requestPermissions(new String[]{Manifest.permission.CAMERA},41);
        else startActivityForResult(new Intent(this,ScanActivity.class),42);
    }
    @Override public void onRequestPermissionsResult(int req,String[] permissions,int[] grants){
        super.onRequestPermissionsResult(req,permissions,grants);
        if(req==41 && grants.length>0 && grants[0]==PackageManager.PERMISSION_GRANTED)scan();
        else notifyText("unavailable");
    }
    @Override public void onActivityResult(int req,int result,Intent value){
        super.onActivityResult(req,result,value);
        if(result!=RESULT_OK || value==null || session!=null)return;
        if(req==42)checkPair(value.getStringExtra("qr"));
        if(req==43)io.execute(()->{
            try{
                String raw=ScanActivity.fromImage(this,value.getData());
                ui.post(()->{if(!isDestroyed() && !isFinishing() && session==null)checkPair(raw);});
            }catch(Exception e){ui.post(()->notifyText("error"));}
        });
    }
    void checkPair(String raw){
        if(busy || session!=null)return;
        try{
            JSONObject addr=Link.parse(raw);
            String device=name.getText().toString().trim();
            if(device.isEmpty()){name.requestFocus();return;}
            new AlertDialog.Builder(this).setTitle(t("pair")).setMessage(
                addr.getString("host")+":"+addr.getInt("port")+"\n\n"+device+"\n"+t("secret"))
                .setPositiveButton(t("ok"),(d,i)->connect(addr,device)).setNegativeButton(t("cancel"),null).show();
        }catch(Exception e){status.setText(t("error"));}
    }
    void connect(JSONObject addr,String device){
        if(busy || session!=null)return;
        busy=true;pair.setEnabled(false);status.setText("…");
        io.execute(()->{
            try{
                JSONObject r=Link.call(addr,true,new JSONObject().put("code",addr.remove("code")).put("name",device));
                addr.put("token",r.getString("token")).put("device",r.getString("device"))
                    .put("after",0).put("history",new JSONArray()).put("outbox",new JSONArray());
                ui.post(()->{
                    if(isDestroyed())return;
                    busy=false;
                    try{link.save(addr);session=addr;code.setText("");epoch++;online=true;build();schedule(0);}
                    catch(Exception e){status.setText(t("error"));pair.setEnabled(true);}
                });
            }catch(Exception e){ui.post(()->{busy=false;pair.setEnabled(true);status.setText(t("error"));});}
        });
    }

    void chatPage(){
        LinearLayout head=line(root,box(true),14);
        LinearLayout title=add(head,box(false),0,-2,1,0);
        line(title,label(t("pc")+" · "+session.optString("host"),16,FG,true),0);
        status=line(title,label("",13,DIM,false),2);
        head.addView(button(t("revoke"),false,()->new AlertDialog.Builder(this)
            .setMessage(t("remove")).setNegativeButton(t("cancel"),null)
            .setPositiveButton(t("ok"),(d,i)->forget(true)).show()));
        scroll=add(root,new ScrollView(this),-1,0,1,12);
        feed=box(false);scroll.addView(feed);
        draft=line(root,field(t("message"),2000),12);
        draft.setText(shared);shared="";
        LinearLayout row=line(root,box(true),10);
        add(row,button(t("apps"),false,()->appPicker(draft.getText().toString().trim())),0,-2,1,0);
        add(row,new View(this),dp(10),1,0,0);
        add(row,button(t("send"),true,this::send),0,-2,1,0);
        drawMessages();updateStatus();
    }
    void updateStatus(){
        if(session==null)return;
        int count=session.optJSONArray("outbox").length();
        status.setText((online?"● ":"○ ")+t(online?"online":"offline")+
                (count==0?"":" · "+t("queued")+" "+count));
        status.setTextColor(online?SEA:DIM);
    }
    String describe(String action){
        String[] words=action.split("_",2);
        return t(words[0])+(words.length==1?"":" · "+t(words[1]));
    }
    void drawMessages(){
        if(session==null)return;
        feed.removeAllViews();
        JSONArray items=session.optJSONArray("history"),queue=session.optJSONArray("outbox");
        Set<Long> handled=new HashSet<>();
        for(JSONArray source:new JSONArray[]{items,queue})
            for(int i=0;i<source.length();i++)handled.add(source.optJSONObject(i).optLong("reply_to",-1));
        if(items.length()+queue.length()==0)line(feed,label(t("empty"),16,DIM,false),30);
        for(JSONArray source:new JSONArray[]{items,queue}){
            for(int i=0;i<source.length();i++){
                JSONObject m=source.optJSONObject(i);
                boolean pending=source==queue,own=pending||"phone".equals(m.optString("sender"));
                long id=m.optLong("id");
                String action=m.optString("action",m.has("outcome")?"result":"message");
                String text=m.optString("text",m.optString("outcome"));
                LinearLayout row=line(feed,box(true),8);
                row.setGravity(own?Gravity.END:Gravity.START);
                if(own)add(row,new View(this),dp(32),1,0,0);
                LinearLayout bubble=add(row,box(false),-2,-2,0,0);
                bubble.setPadding(dp(14),dp(11),dp(14),dp(11));
                bubble.setBackground(shape(own?ACCENT:CARD,own?ACCENT:LINE,14));
                if(action.equals("result"))text="#"+m.optLong("reply_to")+" · "+t(text);
                boolean task=!own && !action.equals("message") && !action.equals("result");
                if(task)line(bubble,label(describe(action)+" · #"+id,14,SEA,true),0);
                TextView textView=line(bubble,label(text,16,FG,false),0);
                textView.setTextIsSelectable(true);
                if(task && !handled.contains(id)){
                    if(expired(m))line(bubble,label(t("expired"),13,DIM,false),6);
                    else {
                        String data=text;
                        line(bubble,button(t("open"),true,()->review(action,data,m)),9);
                    }
                }
                String when=pending?t("queued"):android.text.format.DateFormat.getTimeFormat(this)
                        .format(new Date(1000L*m.optLong("stamp")));
                line(bubble,label(t(own?"phone":"pc")+" · "+when,12,own?0xffcbf5eb:DIM,false),4);
            }
        }
        scroll.post(()->scroll.fullScroll(View.FOCUS_DOWN));
    }
    boolean expired(JSONObject message){
        long now=SystemClock.elapsedRealtime()/1000+clockOffset;
        return clockOffset!=0 && now>=message.optLong("stamp")+session.optLong("ttl",600);
    }
    void appPicker(String text){
        ArrayList<String> ops=new ArrayList<>();
        for(String name:Actions.apps.keySet())ops.add("open_"+name);
        if(!text.isEmpty()){
            for(String name:Actions.apps.keySet())ops.add("share_"+name);
            ops.addAll(Arrays.asList("map","calendar","dial"));
        }
        ops.add("camera");
        String[] labels=new String[ops.size()];
        for(int i=0;i<labels.length;i++)labels[i]=describe(ops.get(i));
        new AlertDialog.Builder(this).setTitle(t("apps")).setItems(labels,
            (dialog,index)->review(ops.get(index),text,null)).show();
    }
    void review(String action,String text,JSONObject task){
        int expected=epoch;
        if(task!=null && (!online || expired(task))){notifyText(online?"expired":"offline");return;}
        new AlertDialog.Builder(this).setTitle(describe(action))
            .setMessage(text+"\n\n"+t("review"))
            .setPositiveButton(t("ok"),(d,i)->{
                if(expected!=epoch || !visible)return;
                if(task!=null && (!online||expired(task))){notifyText(online?"expired":"offline");return;}
                String outcome="opened";
                try{startActivity(Actions.request(this,action,text));}
                catch(Exception ex){outcome="unavailable";notifyText(outcome);}
                if(task!=null)report(task,outcome);
            }).setNegativeButton(t("cancel"),(d,i)->{
                if(task!=null && expected==epoch)report(task,"declined");
            }).show();
    }
    void report(JSONObject task,String outcome){
        try{enqueue(new JSONObject().put("reply_to",task.getLong("id")).put("outcome",outcome));}
        catch(Exception e){notifyText("error");}
    }
    void send(){
        String text=draft.getText().toString().trim();
        if(text.isEmpty())return;
        try{enqueue(new JSONObject().put("text",text));draft.setText("");}
        catch(Exception e){notifyText("error");}
    }
    void enqueue(JSONObject item) throws Exception {
        JSONObject next=new JSONObject(session.toString());
        JSONArray pending=next.getJSONArray("outbox");
        if(pending.length()>=100)throw new IllegalStateException("outbox full");
        pending.put(item.put("nonce",UUID.randomUUID().toString()));
        link.save(next);
        session=next;drawMessages();updateStatus();schedule(0);
    }
    void forget(boolean ask){
        if(session==null)return;
        JSONObject old=session;epoch++;session=null;shared="";online=false;busy=false;clockOffset=0;
        ui.removeCallbacks(tick);
        if(ask)io.execute(()->{
            try{Link.call(old,false,new JSONObject().put("forget",true));}
            catch(Exception e){ui.post(()->notifyText("offline"));}
        });
        try{link.clear();}catch(Exception e){notifyText("error");}
        build();
    }
    void schedule(int delay){
        ui.removeCallbacks(tick);
        if(session!=null && visible)ui.postDelayed(tick,delay);
    }
    void synchronize(){
        if(session==null || !visible || busy)return;
        final int expected=epoch;
        final JSONObject addr=session;
        final JSONObject item=session.optJSONArray("outbox").optJSONObject(0);
        busy=true;
        io.execute(()->{
            try {
                JSONObject body=new JSONObject().put("after",addr.getLong("after"));
                if(item!=null)body.put("post",item);
                JSONObject reply=Link.call(addr,false,body);
                ui.post(()->{
                    if(isDestroyed() || expected!=epoch)return;
                    busy=false;
                    try {
                        JSONObject next=new JSONObject(session.toString());
                        JSONArray history=next.getJSONArray("history"),incoming=reply.getJSONArray("messages");
                        if(item!=null && !reply.isNull("saved"))next.getJSONArray("outbox").remove(0);
                        for(int n=0;n<incoming.length();n++){
                            JSONObject m=incoming.getJSONObject(n);
                            next.put("after",m.getLong("id"));history.put(m);
                        }
                        while(history.length()>120)history.remove(0);
                        next.put("ttl",reply.getInt("action_ttl"));
                        clockOffset=reply.getLong("now")-SystemClock.elapsedRealtime()/1000;
                        online=true;
                        if(incoming.length()>0 || item!=null){
                            link.save(next);session=next;drawMessages();
                        }
                        updateStatus();
                        schedule(next.getJSONArray("outbox").length()>0 || incoming.length()==100?120:2300);
                    }catch(Exception e){online=false;updateStatus();schedule(4500);}
                });
            }catch(Exception e){
                ui.post(()->{
                    if(isDestroyed() || expected!=epoch)return;
                    busy=false;online=false;
                    if(e instanceof Link.Rejected){forget(false);notifyText("lost");return;}
                    if(e instanceof Link.Conflict && item!=null){
                        try{session.getJSONArray("outbox").remove(0);link.save(session);drawMessages();}
                        catch(Exception ignored){/* display a retry warning below */}
                        notifyText("error");
                    }
                    updateStatus();schedule(3600);
                });
            }
        });
    }
    @Override protected void onResume(){super.onResume();visible=true;schedule(0);}
    @Override protected void onPause(){visible=false;online=false;ui.removeCallbacks(tick);super.onPause();}
    @Override protected void onDestroy(){epoch++;io.shutdown();super.onDestroy();}
}
