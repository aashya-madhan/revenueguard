const assert = require('node:assert/strict');
const { chromium } = require('playwright-core');
const { mkdirSync } = require('node:fs');
const path = require('node:path');
const target = new URL(process.env.REVENUEGUARD_BROWSER_URL || 'about:blank');
if (process.env.REVENUEGUARD_TEST_ISOLATED !== '1' || target.protocol !== 'http:' ||
    target.hostname !== '127.0.0.1' || !target.port || target.pathname !== '/' ||
    target.username || target.password || target.search || target.hash) {
  throw new Error('Set an explicit loopback test URL and acknowledge isolation.');
}
const base = target.origin;
const output = path.join(__dirname, 'artifacts');
mkdirSync(output, { recursive: true });

(async () => {
 const browser = await chromium.launch({executablePath: process.env.REVENUEGUARD_BROWSER_EXECUTABLE,headless:true});
 try {
  const page = await browser.newPage({viewport:{width:1440,height:960}});
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  const width = async () => assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), 'Unexpected page overflow ' + (await page.url()));
  const settle = () => page.locator('#loading-overlay').waitFor({state:'hidden'});
  const post = (selector, values) => page.evaluate(async ({selector,values}) => {
    const form = document.querySelector(selector);
    const data = new FormData(form);
    for (const [name,value] of Object.entries(values)) data.set(name,value);
    return (await fetch(form.action,{method:'POST',body:data})).status;
  }, {selector,values});
   const probe = await page.request.get(base + '/__revenueguard_browser_test__', { maxRedirects: 0 });
  assert.equal(await probe.text(), 'isolated synthetic RevenueGuard test');
  await page.goto(base + '/signup');
  for (const [name,value] of Object.entries({full_name:'Test Analyst',company_name:'Synthetic Store',email:'sample@example.test',password:'Synthetic_test_439',confirm:'Synthetic_test_439'})) await page.locator('[name='+name+']').fill(value);
  await page.getByRole('button',{name:'Create account'}).click();
  await page.getByRole('heading',{name:'No data yet'}).waitFor();
  const logout = page.waitForRequest(r => r.url().endsWith('/logout') && r.method() === 'POST');
  await page.getByRole('button',{name:'Sign out'}).click();
  await logout;
  await page.getByRole('button',{name:'Sign in'}).waitFor();
  await page.locator('[name=email]').fill('sample@example.test');
  await page.locator('[name=password]').fill('Synthetic_test_439');
  await page.getByLabel('Remember me').check();
  await page.getByRole('button',{name:'Sign in'}).click();
  await page.getByRole('heading',{name:'No data yet'}).waitFor();
  await page.goto(base + '/data/categories');
  await page.getByRole('button',{name:'Add Category'}).focus();
  await page.keyboard.press('Enter');
  assert.equal(await page.locator('#field-name').evaluate(e => e === document.activeElement),true);
  await page.getByLabel('Category Name').fill('Accessories');
  await page.locator('form[action="/data/categories"] button[type=submit]').click();
  await page.getByText('Accessories',{exact:true}).waitFor();
  await page.goto(base + '/data/products');
  assert.equal(await post('form[action="/data/products"]',{name:'Sample product',sku:'SKU-101',unit_price:'25.00',cost_price:'10.00',stock_qty:'4',category_id:'1'}),200);
  await page.reload();
  await page.getByText('Sample product',{exact:true}).waitFor();
  await page.goto(base+'/data/orders');
  for (const values of [
    {order_date:'2025-01-20',status:'Completed',gross_revenue:'50',discount_amount:'5',tax_amount:'2'},
    {order_date:'2025-02-11',status:'Completed',gross_revenue:'75',discount_amount:'15',shipping_cost:'4'},
    {order_date:'2025-02-19',status:'Cancelled',gross_revenue:'30',discount_amount:'0'}]) {
    assert.equal(await post('#order-form',values),200);
  }
  await page.goto(base+'/data/orders/1');
  await page.getByRole('button',{name:'Add Item'}).click();
  await page.getByLabel('Product',{exact:true}).selectOption('1');
  assert.equal(await page.locator('#uprice').inputValue(),'25.00');
  assert.equal(await post('#item-form form',{product_id:'1',quantity:'2',unit_price:'25'}),200);
  await page.goto(base+'/data/refunds');
  assert.equal(await post('form[action="/data/refunds"]',{order_id:'1',refund_date:'2025-02-22',amount:'12',reason:'Synthetic partial refund'}),200);
  await page.goto(base);
  await page.waitForFunction(() => window.Chart && Chart.getChart('chart-components'));
  await settle();
  assert.equal(await page.locator('#kv-net').textContent(),'105.00');
  await width();
  await page.getByText(/2 of 2 completed orders have both amounts/).waitFor();
  await page.screenshot({path:output+'/overview.png',fullPage:true});
  await page.locator('#period-start').fill('2025-02-01');
  await page.locator('#period-end').fill('2025-01-01');
  await page.getByRole('button',{name:'Apply period'}).click();
  await page.getByText('The end date must be on or after the start date.').waitFor();
  await page.locator('#period-end').fill('2025-02-28');
  await page.getByRole('button',{name:'Apply period'}).click();
  await settle();
  assert.equal(await page.locator('#kv-net').textContent(),'60.00');
  assert.equal(await page.locator('#kv-refunds').textContent(),'12.00');
  await page.getByRole('link',{name:'Reconciliation',exact:true}).click();
  await page.getByRole('link',{name:'Review order #2'}).waitFor();
  await settle();
  await page.screenshot({path:output+'/reconciliation.png',fullPage:true});
  for (const size of [768,360]) {
    await page.setViewportSize({width:size,height:820});
    await width();
    await page.getByRole('link',{name:'Performance',exact:true}).click();
    await page.getByRole('heading',{name:'Product performance',exact:true,level:1}).waitFor();
    await settle();
    await width();
    await page.getByRole('link',{name:'Data management',exact:true}).click();
    await width();
    await page.getByRole('link',{name:'Reconciliation',exact:true}).click();
    await page.getByRole('link',{name:'Review order #2'}).waitFor();
    await width();
  }
  await page.getByRole('link',{name:'Review order #2'}).click();
  await page.getByRole('heading',{name:'Order #2',exact:true}).waitFor();
  await width();
  await page.goto(base+'/data/orders/1');
  await page.getByText('Synthetic partial refund',{exact:true}).waitFor();
  await page.goto(base + '/data/refunds');
  assert.equal(await page.locator('form[action^="/data/refunds/"]').count(), 0);
  await page.goto(base + '/data/products');
  assert.equal(await post('form[action="/data/products/1/delete"]', {}), 200);
  await page.goto(base + '/#products');
  const historicalRow = page.locator('#tbl-products tbody tr').filter({hasText:'Product unavailable'});
  await historicalRow.getByText('50.00',{exact:true}).waitFor();
  assert.equal(await historicalRow.getByText('Unavailable',{exact:true}).count(), 2);
  await page.getByRole('link',{name:'Overview',exact:true}).click();
  await settle();
  await page.waitForFunction(() => document.querySelector('#kv-net').textContent === '105.00');
  await width();
  await page.screenshot({path:output+'/mobile.png'});
  await page.getByRole('link',{name:'Metric definitions',exact:true}).click();
  await page.getByRole('heading',{name:'Reporting definitions'}).waitFor();
  assert.deepEqual(errors,[]);
  await page.route('https://cdn.jsdelivr.net/npm/chart.js@*/dist/chart.umd.min.js',route=>route.abort());
  await page.goto(base);
  await settle();
  assert.equal(await page.locator('#kv-net').textContent(),'105.00');
  await page.locator('#chart-revenue-trend-values summary').click();
  await page.getByText('Jan 2025 · Completed gross merchandise · 50.00',{exact:true}).waitFor();
  console.log('Browser passed: normal Chart.js and outage fallback, signup/login/POST logout, data forms, financial periods, reconciliation and widths 360/768/1440.');
 } finally {await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
