package uz.abror.ai;

import android.Manifest;
import android.app.*;
import android.content.*;
import android.content.pm.PackageManager;
import android.graphics.*;
import android.graphics.drawable.GradientDrawable;
import android.os.*;
import android.view.*;
import android.widget.*;
import java.util.*;
import org.json.*;

public class MainActivity extends Activity {
    private final int BG=0xff09141f, PANEL=0xff102536, LINE=0xff25475a, CYAN=0xff79e5d8, WHITE=0xffeaf4fa, MUTED=0xff9db6c7;
    private final Handler ui=new Handler(Looper.getMainLooper());
    private LinearLayout layout, connectPanel;
    private EditText address,code, question;
    private Spinner mode,role;
    private Button pair,live,wake,stop,send,logout;
    private TextView status,dialog,connection,roleText;
    private Orb orb;
    private boolean foreground=false,starting=false,wakeSelection=true,settingRole=false,pendingPermissionStart=false;
    private static final String[] ROLES={"jarvis","friday","edith"};
    private final Runnable refresh=new Runnable(){public void run(){render();if(foreground)ui.postDelayed(this,200);}};
    private int dp(float n){return (int)(n*getResources().getDisplayMetrics().density+.5f);}
    private GradientDrawable bg(int c,int radius,int outline){
        GradientDrawable g=new GradientDrawable();g.setColor(c);g.setCornerRadius(dp(radius));if(outline!=0)g.setStroke(dp(1),outline);return g;
    }
    private TextView label(String t,int sp,int color){TextView v=new TextView(this);v.setText(t);v.setTextSize(sp);v.setTextColor(color);return v;}
    private void add(LinearLayout p,View v,int margin){LinearLayout.LayoutParams l=new LinearLayout.LayoutParams(-1,-2);l.topMargin=dp(margin);p.addView(v,l);}
    private LinearLayout panel(){LinearLayout p=new LinearLayout(this);p.setOrientation(LinearLayout.VERTICAL);p.setPadding(dp(16),dp(16),dp(16),dp(16));p.setBackground(bg(PANEL,18,LINE));return p;}
    private Button btn(String t,boolean primary){Button b=new Button(this);b.setText(t);b.setAllCaps(false);b.setTextSize(15);b.setTextColor(primary?BG:WHITE);b.setMinHeight(dp(48));b.setBackground(bg(primary?CYAN:0xff173346,12,primary?0:LINE));return b;}
    private EditText field(String hint,boolean secret){EditText e=new EditText(this);e.setTextColor(WHITE);e.setHintTextColor(MUTED);e.setHint(hint);e.setTextSize(15);e.setPadding(dp(12),dp(12),dp(12),dp(12));e.setBackground(bg(BG,12,LINE));e.setInputType(secret?129: android.text.InputType.TYPE_CLASS_TEXT|android.text.InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);e.setSingleLine(true);return e;}
    private Spinner spinner(String[] names){
        Spinner s=new Spinner(this);ArrayAdapter<String> a=new ArrayAdapter<>(this,android.R.layout.simple_spinner_item,names);
        a.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);s.setAdapter(a);s.setBackgroundTintList(android.content.res.ColorStateList.valueOf(CYAN));return s;
    }
    private void row(LinearLayout p,View a,View b){LinearLayout r=new LinearLayout(this);r.setOrientation(LinearLayout.HORIZONTAL);
        LinearLayout.LayoutParams l=new LinearLayout.LayoutParams(0,-2,1);l.rightMargin=dp(5);r.addView(a,l);
        l=new LinearLayout.LayoutParams(0,-2,1);l.leftMargin=dp(5);r.addView(b,l);add(p,r,9);}
    @Override public void onCreate(Bundle b){
        super.onCreate(b);
        getWindow().setStatusBarColor(BG);getWindow().setNavigationBarColor(BG);
        ScrollView sc=new ScrollView(this);sc.setFillViewport(true);sc.setBackgroundColor(BG);
        layout=new LinearLayout(this);layout.setOrientation(LinearLayout.VERTICAL);layout.setPadding(dp(20),dp(22),dp(20),dp(30));sc.addView(layout);setContentView(sc);
        if(Build.VERSION.SDK_INT>=35)layout.setOnApplyWindowInsetsListener((v,i)->{android.graphics.Insets in=i.getInsets(WindowInsets.Type.systemBars());v.setPadding(dp(20)+in.left,dp(18)+in.top,dp(20)+in.right,dp(24)+in.bottom);return i;});
        TextView brand=label("ABROR AI",30,WHITE);brand.setTypeface(null,Typeface.BOLD);add(layout,brand,0);
        add(layout,label("V7.0 · MOBILITY",13,CYAN),4);
        LinearLayout hero=panel();orb=new Orb();LinearLayout.LayoutParams or=new LinearLayout.LayoutParams(-1,dp(175));hero.addView(orb,or);
        roleText=label("JARVIS",20,WHITE);roleText.setGravity(Gravity.CENTER);roleText.setTypeface(null,Typeface.BOLD);add(hero,roleText,0);
        status=label(Shared.status,15,MUTED);status.setGravity(Gravity.CENTER);add(hero,status,8);
        connection=label("Ulanmagan",12,CYAN);connection.setGravity(Gravity.CENTER);add(hero,connection,5);
        add(layout,hero,16);

        connectPanel=panel();add(connectPanel,label("Xavfsiz ulanish",17,WHITE),0);
        mode=spinner(new String[]{"LOKAL · noutbuk","BULUT · shaxsiy HTTPS server"});add(connectPanel,mode,7);
        address=field("https://...ts.net:8443",false);address.setInputType(android.text.InputType.TYPE_CLASS_TEXT|android.text.InputType.TYPE_TEXT_VARIATION_URI);add(connectPanel,address,8);
        code=field("Juftlash kodi",true);add(connectPanel,code,8);
        pair=btn("Juftlash",true);logout=btn("Ulanishni uzish",false);row(connectPanel,pair,logout);add(layout,connectPanel,12);
        mode.setOnItemSelectedListener(new android.widget.AdapterView.OnItemSelectedListener(){
            public void onItemSelected(AdapterView<?> p,View v,int n,long id){address.setHint(n==0?"https://...ts.net:8443":"https://shaxsiy-server...");}
            public void onNothingSelected(AdapterView<?> p){}
        });
        pair.setOnClickListener(v->pair());
        logout.setOnClickListener(v->logout());

        LinearLayout controls=panel();add(controls,label("Ovozli suhbat",17,WHITE),0);
        role=spinner(new String[]{"JARVIS","FRIDAY","EDITH"});add(controls,role,5);
        role.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener(){
            public void onItemSelected(AdapterView<?> p,View v,int pos,long id){if(!settingRole&&!Shared.running&&!Shared.busy)Shared.role=ROLES[pos];}
            public void onNothingSelected(AdapterView<?> p){}
        });
        live=btn("Jonli suhbat",true);wake=btn("“Salom, JARVIS”",false);row(controls,live,wake);
        stop=btn("Tinglashni to‘xtatish",false);add(controls,stop,10);
        add(controls,label("Mikrofon faqat siz yoqqaningizda ishlaydi. 30 daqiqalik sessiya; gaplashish navbat bilan.",13,MUTED),10);
        live.setOnClickListener(v->askConsent(false));wake.setOnClickListener(v->askConsent(true));
        stop.setOnClickListener(v->{if(Shared.running)startService(new Intent(this,VoiceService.class).setAction(VoiceService.STOP));});
        add(layout,controls,12);

        LinearLayout chat=panel();add(chat,label("Oxirgi suhbat",18,WHITE),0);
        dialog=label("Savol bering yoki ovozli suhbatni boshlang.",16,WHITE);dialog.setTextIsSelectable(true);add(chat,dialog,12);
        question=field("Savolingizni yozing…",false);question.setSingleLine(false);question.setMinLines(2);question.setInputType(android.text.InputType.TYPE_CLASS_TEXT|android.text.InputType.TYPE_TEXT_FLAG_MULTI_LINE);add(chat,question,14);
        send=btn("Yuborish",true);add(chat,send,8);send.setOnClickListener(v->send());
        add(layout,chat,12);
        render();
    }
    private void render(){
        Client c=Shared.client;boolean paired=c!=null&&!c.token.isEmpty(), idle=!Shared.running&&!Shared.busy&&!starting;
        status.setText(Shared.status);roleText.setText(WakeCommand.name(Shared.role));
        connection.setText(paired?(c.mode.equals("local")?"LOKAL · Juftlangan":"BULUT · Juftlangan"):"Ulanmagan");
        int idx=Arrays.asList(ROLES).indexOf(Shared.role);if(idx>=0&&role.getSelectedItemPosition()!=idx){settingRole=true;role.setSelection(idx);settingRole=false;}
        pair.setEnabled(idle&&!paired);logout.setEnabled(idle&&paired);mode.setEnabled(idle&&!paired);address.setEnabled(idle&&!paired);code.setEnabled(idle&&!paired);
        role.setEnabled(idle);live.setEnabled(idle&&paired);wake.setEnabled(idle&&paired);stop.setEnabled(Shared.running);send.setEnabled(idle&&paired);question.setEnabled(idle&&paired);
        dialog.setText(Shared.transcript.isEmpty()&&Shared.reply.isEmpty()?"Savol bering yoki ovozli suhbatni boshlang.":"SIZ\n"+Shared.transcript+"\n\n"+WakeCommand.name(Shared.role)+"\n"+Shared.reply);
        orb.invalidate();
    }
    private void pair(){
        if(Shared.busy||Shared.running)return;
        final String a=address.getText().toString(), p=code.getText().toString().trim(), m=mode.getSelectedItemPosition()==0?"local":"cloud";
        if(p.isEmpty()){Shared.status="Juftlash kodini kiriting.";return;}
        code.setText("");Shared.busy=true;Shared.status="HTTPS orqali juftlanmoqda…";render();
        new Thread(()->{
            try{
                Client c=new Client(a,m);JSONArray history=c.pair(p);Shared.client=c;
                Shared.transcript="";Shared.reply="";
                if(history!=null){for(int i=0;i<history.length();i++){JSONObject item=history.optJSONObject(i);if(item==null)continue;String content=item.optString("content",item.optString("text",""));if(item.optString("role").equals("user"))Shared.transcript=content;else if(item.optString("role").equals("assistant"))Shared.reply=content;}}
                Shared.status="Tayyor. Jonli suhbatni boshlang.";
            }catch(Exception e){Shared.status="Juftlash xatosi: "+nice(e);}
            finally{Shared.busy=false;}
        },"abror-pair").start();
    }
    private void logout(){
        final Client c=Shared.client;if(c==null||Shared.running||Shared.busy)return;
        Shared.busy=true;Shared.status="Ulanish uzilmoqda…";render();
        new Thread(()->{try{c.logout();}finally{Shared.client=null;Shared.transcript="";Shared.reply="";Shared.status="Ulanish uzildi.";Shared.busy=false;}},"abror-logout").start();
    }
    private void send(){
        final Client c=Shared.client;final String q=question.getText().toString().trim(),r=Shared.role;
        if(c==null||q.isEmpty()||Shared.running||Shared.busy)return;
        if(q.length()>1800){Shared.status="Savolni 1800 belgigacha qisqartiring.";return;}
        Shared.transcript=q;Shared.reply="";question.setText("");Shared.status="Javob tayyorlanmoqda…";Shared.busy=true;render();
        new Thread(()->{try{Shared.reply=c.chat(q,r,false,t->Shared.reply=t);Shared.status="Tayyor.";}
            catch(Exception e){Shared.status=nice(e);if(e instanceof Client.AuthException)c.token="";}
            finally{Shared.busy=false;}},"abror-text").start();
    }
    private static String nice(Exception e){return e.getMessage()==null?"Aloqa yoki xizmat xatosi.":e.getMessage();}
    private void askConsent(boolean w){
        Client c=Shared.client;if(c==null||Shared.running||Shared.busy||starting)return;
        wakeSelection=w;
        String where=c.mode.equals("local")?"Ovoz bo‘laklari Tailscale orqali noutbukdagi lokal tanish modeliga yuboriladi.":"Ovoz bo‘laklari shaxsiy server orqali OpenAI xizmatiga yuboriladi; API to‘lovi bo‘lishi mumkin.";
        new AlertDialog.Builder(this).setTitle("Ovozli suhbatga rozilik")
            .setMessage(where+" Madina ovozi uchun javob matni onlayn ovoz xizmatiga yuboriladi. Chaqirish rejimida ham ovoz bo‘laklari nomni tekshirish uchun serverga yuboriladi. Ekran qulflansa ham Android ruxsat berganida tinglash davom etadi; bildirishnomadan darhol to‘xtatishingiz mumkin. Atrofdagi shaxslar roziligiga e’tibor bering.")
            .setNegativeButton("Bekor",null).setPositiveButton("Roziman, boshlash",(d,i)->permissions()).show();
    }
    private void permissions(){
        ArrayList<String> missing=new ArrayList<>();
        if(checkSelfPermission(Manifest.permission.RECORD_AUDIO)!=PackageManager.PERMISSION_GRANTED)missing.add(Manifest.permission.RECORD_AUDIO);
        if(Build.VERSION.SDK_INT>=33&&checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)!=PackageManager.PERMISSION_GRANTED)missing.add(Manifest.permission.POST_NOTIFICATIONS);
        if(Build.VERSION.SDK_INT>=31&&checkSelfPermission(Manifest.permission.BLUETOOTH_CONNECT)!=PackageManager.PERMISSION_GRANTED)missing.add(Manifest.permission.BLUETOOTH_CONNECT);
        if(!missing.isEmpty()){requestPermissions(missing.toArray(new String[0]),50);return;}
        launchVoice();
    }
    @Override public void onRequestPermissionsResult(int code,String[] perms,int[] grants){
        super.onRequestPermissionsResult(code,perms,grants);if(code==50){pendingPermissionStart=true;if(foreground){pendingPermissionStart=false;launchVoice();}}
    }
    private void launchVoice(){
        if(!foreground||Shared.running||Shared.busy||Shared.client==null)return;
        if(checkSelfPermission(Manifest.permission.RECORD_AUDIO)!=PackageManager.PERMISSION_GRANTED||
            !getSystemService(NotificationManager.class).areNotificationsEnabled()){
            Shared.status="Mikrofon va bildirishnoma ruxsatlarini yoqing.";return;
        }
        try{
            starting=true;Shared.status="Mikrofon faollashmoqda…";
            startForegroundService(new Intent(this,VoiceService.class).setAction(VoiceService.START).putExtra("consent",true).putExtra("wakeOnly",wakeSelection));
            ui.postDelayed(()->{starting=false;render();},1000);
        }catch(Exception e){starting=false;Shared.status="Ovozli xizmatni ishga tushirib bo‘lmadi.";}
    }
    @Override protected void onResume(){super.onResume();foreground=true;ui.removeCallbacks(refresh);ui.post(refresh);if(pendingPermissionStart){pendingPermissionStart=false;launchVoice();}}
    @Override protected void onPause(){foreground=false;ui.removeCallbacks(refresh);super.onPause();}
    private class Orb extends View{
        private final Paint p=new Paint(Paint.ANTI_ALIAS_FLAG);
        Orb(){super(MainActivity.this);}
        @Override protected void onDraw(Canvas c){
            float cx=getWidth()/2f,cy=getHeight()/2f,rad=Math.min(cx,cy)*.78f;
            float phase=Shared.running?(SystemClock.elapsedRealtime()%6000)/6000f*360:20;
            p.setStyle(Paint.Style.FILL);p.setShader(new RadialGradient(cx,cy,rad,new int[]{0xff17475b,0xff102536},null,Shader.TileMode.CLAMP));c.drawCircle(cx,cy,rad,p);p.setShader(null);
            p.setStyle(Paint.Style.STROKE);p.setStrokeWidth(dp(1));p.setColor(0xff396c7b);c.drawCircle(cx,cy,rad,p);c.drawCircle(cx,cy,rad*.72f,p);
            p.setStrokeWidth(dp(3));p.setColor(Shared.running?CYAN:0xff457c85);c.drawArc(cx-rad,cy-rad,cx+rad,cy+rad,phase,95,false,p);c.drawArc(cx-rad,cy-rad,cx+rad,cy+rad,phase+180,65,false,p);
            p.setStyle(Paint.Style.FILL);p.setColor(CYAN);p.setTextSize(dp(45));p.setTypeface(Typeface.create("sans-serif-medium",Typeface.NORMAL));p.setTextAlign(Paint.Align.CENTER);c.drawText("A",cx,cy-(p.ascent()+p.descent())/2,p);
        }
    }
}
