import { createRouter, createWebHistory } from 'vue-router'

import Overview from '@/views/Overview.vue'
import WorkbenchView from '@/views/WorkbenchView.vue'
import ThermalEvidenceView from '@/views/ThermalEvidenceView.vue'
import AuditReviewView from '@/views/AuditReviewView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'overview', component: Overview },
    { path: '/thermal-evidence', name: 'thermal-evidence', component: ThermalEvidenceView },
    { path: '/audit-review', name: 'audit-review', component: AuditReviewView },
    { path: '/:moduleKey', name: 'module', component: WorkbenchView, props: true },
  ],
})

export default router
