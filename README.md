<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">

<title>GMS Plus UI</title>

<style>
*{
    margin:0;
    padding:0;
    box-sizing:border-box;
    font-family:"Microsoft YaHei";
}

body{
    height:100vh;
    overflow:hidden;
    background:
    linear-gradient(#003d32aa,#001f18cc),
    url("bg.jpg");
    background-size:cover;
    color:white;
}


/* 主容器 */
.app{
    padding:20px;
}


/* 玻璃效果 */
.glass{
    background:rgba(255,255,255,.25);
    backdrop-filter:blur(15px);
    border-radius:22px;
    border:1px solid rgba(255,255,255,.2);
}


/* 顶部 */
.header{
    height:160px;
    padding:25px;
    display:flex;
    align-items:center;
    gap:25px;
}


.avatar{
    width:80px;
    height:80px;
    border-radius:50%;
    background:#0ee;
    overflow:hidden;
}

.avatar img{
    width:100%;
}


.title{
    font-size:24px;
    font-weight:bold;
}

.sub{
    font-size:22px;
}


button{
    border:none;
    color:white;
}


.start{
    margin-top:20px;
    width:110px;
    height:45px;
    border-radius:25px;
    background:#ffffff55;
}


/* 九宫格 */

.grid{
    margin-top:20px;
    display:grid;
    grid-template-columns:repeat(3,1fr);
    gap:14px;
}


.item{
    height:105px;
    display:flex;
    flex-direction:column;
    justify-content:center;
    align-items:center;
    gap:10px;
    background:rgba(255,255,255,.25);
    border-radius:18px;
}


.icon{
    font-size:32px;
}

.text{
    font-size:15px;
}



/* 数据 */

.stats{
    margin-top:25px;
    padding:25px;
}


.numbers{
    display:flex;
    justify-content:space-around;
    font-size:22px;
}


.line{
    height:1px;
    background:#ffffff66;
}


.bigbtn{
    margin-top:15px;
    height:55px;
    border-radius:15px;
    background:#238d7d;
    display:flex;
    justify-content:center;
    align-items:center;
    font-size:20px;
}



/* 底部 */

.nav{
    position:fixed;
    bottom:0;
    left:0;
    width:100%;
    height:80px;
    background:#ffffff22;
    backdrop-filter:blur(20px);

    display:flex;
    justify-content:space-around;
    align-items:center;
}


.nav div{
    text-align:center;
    font-size:14px;
}


.nav span{
    display:block;
    font-size:25px;
}

</style>
</head>


<body>


<div class="app">


<div class="header glass">

<div class="avatar">
<img src="avatar.png">
</div>


<div>

<div class="title">
GMS Plus
</div>

<div class="sub">
人工智能体验馆
</div>

<button class="start">
即将推出
</button>

</div>

</div>



<div class="grid">


<div class="item">
<div class="icon">🥚</div>
金蛋
</div>


<div class="item">
<div class="icon">🍬</div>
刮刮卡
</div>


<div class="item">
<div class="icon">🎰</div>
幸运轮
</div>


<div class="item">
<div class="icon">🎁</div>
礼包
</div>


<div class="item">
<div class="icon">🌐</div>
公司简介
</div>


<div class="item">
<div class="icon">💰</div>
充值
</div>


<div class="item">
<div class="icon">🏢</div>
能源项目
</div>


<div class="item">
<div class="icon">💻</div>
会议回顾
</div>


<div class="item">
<div class="icon">🎓</div>
帮助中心
</div>


</div>



<div class="stats glass">

<div class="numbers">

<div>
0
<br>
<small>团队成员</small>
</div>


<div class="line"></div>


<div>
0.00
<br>
<small>团队间收入</small>
</div>


</div>



<div class="bigbtn">
扩展团队
</div>


<div class="bigbtn">
每月任务
</div>


</div>


</div>



<div class="nav">


<div>
<span>⌂</span>
首页
</div>


<div>
<span>ⓘ</span>
公司简介
</div>


<div>
<span>🤖</span>
人工智能
</div>


<div>
<span>👥</span>
成员单位
</div>


<div>
<span>👤</span>
我的
</div>


</div>


</body>
</html>
