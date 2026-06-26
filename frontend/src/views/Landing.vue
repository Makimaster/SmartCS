<template>
  <div class="landing-page">
    <!-- ========== Header ========== -->
    <header class="header">
      <span class="logo">SMARTCS</span>
      <div class="header-right">
        <router-link class="login-link" to="/login">登录</router-link>
        <router-link class="header-cta" to="/login">免费体验</router-link>
      </div>
    </header>

    <!-- ========== Hero ========== -->
    <section class="hero">
      <div class="hero-left">
        <span class="hero-badge">电商智能客服</span>
        <h1 class="hero-headline">让每一位进店的客户，都感受到被重视</h1>
        <p class="hero-subline">像你的金牌客服一样懂客户，24 小时不下线</p>
        <div class="hero-btns">
          <router-link class="btn-primary" to="/login">免费体验</router-link>
          <a class="btn-outline" href="#">查看演示</a>
        </div>
      </div>
    </section>

    <!-- ========== Trust Tags ========== -->
    <section class="trust-section">
      <span class="trust-tag tag-outline">无需下载安装</span>
      <span class="trust-tag tag-outline">1 小时部署上线</span>
      <span class="trust-tag tag-outline">数据安全加密</span>
      <span class="trust-tag tag-outline">主流平台接入</span>
      <span class="trust-tag tag-filled">7 天免费试用</span>
      <span class="trust-tag tag-outline">零门槛</span>
    </section>

    <!-- ========== Features ========== -->
    <section class="features">
      <h2 class="features-title">六大核心能力</h2>
      <p class="features-subtitle">不只是功能多，而是每个功能都解决一个真实的业务痛点</p>

      <div class="features-row">
        <div class="feature-card card-warm">
          <h3 class="card-title">智能应答</h3>
          <p class="card-highlight">80% 常见问题 AI 秒回</p>
          <p class="card-desc">发货时间、退换货政策、尺码建议……重复问题不再占用人工时间</p>
        </div>
        <div class="feature-card card-yellow">
          <h3 class="card-title">智能推荐</h3>
          <p class="card-highlight">客单价平均提升 15—30%</p>
          <p class="card-desc">聊天中自然推荐匹配商品，理解客户需求精准搭配</p>
        </div>
        <div class="feature-card card-warm">
          <h3 class="card-title">订单查询</h3>
          <p class="card-highlight">客户自助查单，不用排队</p>
          <p class="card-desc">物流跟踪 · 订单状态 · 修改地址，释放 30% 重复工作量</p>
        </div>
      </div>

      <div class="features-row">
        <div class="feature-card card-white">
          <h3 class="card-title-sm">售后引导</h3>
          <p class="card-desc-sm">退换货流程自动化，减少纠纷降低客诉率</p>
        </div>
        <div class="feature-card card-white">
          <h3 class="card-title-sm">情感感知</h3>
          <p class="card-desc-sm">不满情绪秒级识别，关键时刻无缝转接人工</p>
        </div>
        <div class="feature-card card-white">
          <h3 class="card-title-sm">数据看板</h3>
          <p class="card-desc-sm">客服效率一目了然，自动解决率与满意度趋势</p>
        </div>
      </div>
    </section>

    <!-- ========== Data Stats ========== -->
    <section class="data-stats">
      <div class="stat-item">
        <span class="stat-number">99.7%</span>
        <span class="stat-label">常见问题自动解决率</span>
      </div>
      <div class="stat-item">
        <span class="stat-number">&lt; 0.3s</span>
        <span class="stat-label">平均首次响应时间</span>
      </div>
      <div class="stat-item">
        <span class="stat-number">24/7</span>
        <span class="stat-label">全天候不间断服务</span>
      </div>
      <div class="stat-item">
        <span class="stat-number">- 60%</span>
        <span class="stat-label">客服人力成本下降</span>
      </div>
    </section>

    <!-- ========== Footer ========== -->
    <footer class="footer">
      <span class="footer-logo">SMARTCS</span>
      <p class="footer-tagline">让每一次客户咨询，都变成成交机会</p>
      <div class="footer-links">
        <a href="#">关于我们</a>
        <a href="#">产品文档</a>
        <a href="#">联系我们</a>
        <a href="#">隐私政策</a>
      </div>
      <p class="footer-copy">&copy; 2026 SmartCS. All rights reserved.</p>
    </footer>
  </div>
</template>

<script setup lang="ts">
// SmartCS Landing Page — 温暖电商风
</script>

<style scoped>
/* ========================================
   Design System — 暖珊瑚/陶土色系
   ======================================== */

.landing-page {
  width: 100%;
  max-width: 1440px;
  margin: 0 auto;
  background: #f1efe8;
  overflow: hidden;
}

/* ---- Header ---- */
.header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  width: 100%;
  height: 64px;
  padding: 0 80px;
  background: #faece7;
  box-sizing: border-box;
}

.logo {
  font-size: 18px;
  font-weight: 800;
  color: #993c1d;
  letter-spacing: 1.5px;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 12px;
}

.login-link {
  font-size: 14px;
  font-weight: 500;
  color: #d85a30;
  text-decoration: none;
  cursor: pointer;
}

.header-cta {
  display: inline-flex;
  align-items: center;
  padding: 8px 20px;
  background: #d85a30;
  color: #ffffff;
  font-size: 14px;
  font-weight: 600;
  border-radius: 6px;
  text-decoration: none;
}

/* ---- Hero ---- */
.hero {
  display: flex;
  align-items: center;
  width: 100%;
  height: 520px;
  padding: 0 80px;
  background: #faece7;
  gap: 80px;
  box-sizing: border-box;
}

.hero-left {
  display: flex;
  flex-direction: column;
  width: 520px;
  gap: 20px;
}

.hero-badge {
  display: inline-flex;
  align-self: flex-start;
  padding: 6px 16px;
  background: #f5c4b3;
  color: #993c1d;
  font-size: 12px;
  font-weight: 500;
  border-radius: 20px;
}

.hero-headline {
  font-size: 42px;
  font-weight: 700;
  color: #4a1b0c;
  line-height: 1.2;
}

.hero-subline {
  font-size: 16px;
  color: #d85a30;
  line-height: 1.5;
}

.hero-btns {
  display: flex;
  gap: 16px;
  align-items: center;
}

.btn-primary {
  display: inline-flex;
  align-items: center;
  padding: 14px 32px;
  background: #d85a30;
  color: #ffffff;
  font-size: 16px;
  font-weight: 700;
  border-radius: 8px;
  text-decoration: none;
}

.btn-outline {
  display: inline-flex;
  align-items: center;
  padding: 14px 32px;
  background: #faece7;
  color: #d85a30;
  font-size: 16px;
  font-weight: 700;
  border: 1.5px solid #d85a30;
  border-radius: 8px;
  text-decoration: none;
}

/* ---- Trust Tags ---- */
.trust-section {
  display: flex;
  justify-content: space-between;
  align-items: center;
  width: 100%;
  max-width: 1000px;
  margin: 0 auto;
  padding: 32px 80px;
  background: #f1efe8;
  box-sizing: border-box;
}

.trust-tag {
  display: inline-flex;
  padding: 10px 22px;
  border-radius: 20px;
  font-size: 14px;
  font-weight: 500;
}

.tag-outline {
  background: #ffffff;
  color: #993c1d;
  border: 1px solid #f5c4b3;
}

.tag-filled {
  background: #d85a30;
  color: #ffffff;
  font-weight: 700;
  border: none;
}

/* ---- Features ---- */
.features {
  display: flex;
  flex-direction: column;
  width: 100%;
  padding: 56px 80px;
  background: #f1efe8;
  gap: 24px;
  box-sizing: border-box;
}

.features-title {
  font-size: 28px;
  font-weight: 700;
  color: #4a1b0c;
  line-height: 1;
}

.features-subtitle {
  font-size: 15px;
  color: #b4b2a9;
  line-height: 1;
}

.features-row {
  display: flex;
  width: 100%;
  gap: 20px;
}

.feature-card {
  display: flex;
  flex-direction: column;
  flex: 1;
  border-radius: 12px;
}

.card-warm {
  background: #faece7;
  padding: 28px 24px;
  gap: 8px;
}

.card-yellow {
  background: #faeeda;
  padding: 28px 24px;
  gap: 8px;
}

.card-white {
  background: #ffffff;
  padding: 24px 24px;
  gap: 6px;
  border: 1px solid #e5e0da;
}

.card-title {
  font-size: 19px;
  font-weight: 700;
  color: #4a1b0c;
  line-height: 1;
}

.card-highlight {
  font-size: 15px;
  font-weight: 600;
  color: #d85a30;
  line-height: 1;
}

.card-desc {
  font-size: 13px;
  color: #888780;
  line-height: 1.23;
}

.card-title-sm {
  font-size: 17px;
  font-weight: 700;
  color: #4a1b0c;
  line-height: 1;
}

.card-desc-sm {
  font-size: 13px;
  color: #5f5e5a;
  line-height: 1.23;
}

/* ---- Data Stats ---- */
.data-stats {
  display: flex;
  justify-content: space-between;
  align-items: center;
  width: 100%;
  padding: 48px 80px;
  background: #4a1b0c;
  box-sizing: border-box;
}

.stat-item {
  display: flex;
  flex-direction: column;
  flex: 1;
  gap: 4px;
  text-align: center;
  align-items: center;
}

.stat-number {
  font-size: 40px;
  font-weight: 800;
  color: #ffffff;
  line-height: 1;
  white-space: nowrap;
}

.stat-label {
  font-size: 13px;
  color: #f0997b;
  line-height: 1;
  white-space: nowrap;
}

/* ---- Footer ---- */
.footer {
  display: flex;
  flex-direction: column;
  width: 100%;
  padding: 48px 80px;
  background: #4a1b0c;
  gap: 32px;
  box-sizing: border-box;
}

.footer-logo {
  font-size: 20px;
  font-weight: 800;
  color: #f5c4b3;
  letter-spacing: 2px;
  line-height: 1;
}

.footer-tagline {
  font-size: 14px;
  color: #f0997b;
  line-height: 1;
}

.footer-links {
  display: flex;
  gap: 32px;
}

.footer-links a {
  font-size: 13px;
  color: #f5c4b3;
  text-decoration: none;
  line-height: 1;
}

.footer-copy {
  font-size: 11px;
  color: #f5c4b3;
  line-height: 1;
}
</style>